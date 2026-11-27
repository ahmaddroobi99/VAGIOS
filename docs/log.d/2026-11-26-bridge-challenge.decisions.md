# Decisions — bridge-challenge — 2026-11-26 (D1–D4 written 2026-11-25, before the code)

Branch `feat/bridge-challenge` from `integrate/finish-2026-11-22` 6a0f4532, worktree
`.claude/worktrees/m-bridge-challenge`. Brief: batch W2-C of the completion run
(`state/verification/mission-2026-11-25/plan/WAVES.md`): p7-p8 NFR-002.3 (audit finding `addon-trusts-any-listener`),
the pairing and target-identity audit (the owner's directive, P0 item 6), FINAL_SECURITY_REVIEW S11 (added by the
coordinator), and the snapshot part of base SPEC-8.6. Files: `src/voice_os/bridge.py`,
`browser-extension/voice-os-bridge/` (never the manifest's permissions), `tests/test_bridge.py`,
`tests/test_bridge_protocol.py`, `tests/test_addon_js.py`, one item in `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`.

## D1. What the person will meet (written before the code: the rule of 2026-11-16)

The add-on gains a refusal. Voice OS itself asks, refuses and says nothing new.

- **Old behaviour.** Once paired, the add-on sent `Authorization: Bearer <token>` with every poll to whatever
  answered on 127.0.0.1:<port>, and posted the page's report to it. A program that listened on that port while Voice
  OS was not running got the token with the first poll, and each page it then asked for. The options page said only
  "Paired with Voice OS on port N." or "Not paired."
- **New behaviour (an add-on reloaded from this version, 0.3.0).** Before it sends its token or a page, the add-on
  asks the listener to prove that it holds the pairing token (D2). While the proof is missing or wrong it sends
  nothing else: no token, no poll, no page. It asks again every five seconds, so it connects by itself when Voice OS
  is there. The options page says which it is, after "Paired with Voice OS on port N.":
  - "Voice OS proved it has the pairing token, so the add-on answers it."
  - "Nothing answers on that port: Voice OS is not running, or its bridge is off."
  - "The program on that port did not prove it has the pairing token (it answered 403), so nothing was sent to it. A
    Voice OS from before this check cannot prove it: update Voice OS." (the number is the listener's answer)
  - "The program on that port gave a wrong proof of the pairing token, so nothing was sent to it. If Voice OS made a
    new pairing line, save it here again; otherwise another program is using the port."
- **On the Voice OS side nothing changes for the person.** An add-on that refuses looks like an add-on that is not
  there: "the add-on is not connected", and pages are read from the screen as before. No tier, question, approval or
  spoken phrase changes.
- **The owner's Firefox today.** It runs the old add-on until he reloads it (about:debugging, Reload). The old add-on
  never asks for the proof and the server does not require it: poll and result are checked by the token exactly as
  before, so nothing changes for him until the reload. After the reload the add-on must be paired with a Voice OS that
  has this change: with an older one it refuses (the third sentence above). That is the safe direction, and the
  reason it is written here.
- **Regression tests.** Unchanged and still passing: every test in `tests/test_bridge.py` and
  `tests/test_bridge_protocol.py` drives the server with a stand-in add-on that never asks for the proof (`AddOn`,
  `KindAddOn`), so they are the proof that the old add-on keeps working; named on its own in
  `tests/test_bridge.py::ChallengeTests::test_an_add_on_that_never_asks_for_the_proof_still_works`. New:
  `tests/test_bridge.py::ChallengeTests` (the server) and `tests/test_addon_js.py::ChallengeTests` (the add-on's own
  JavaScript under node, as that file already runs it), listed in `docs/status.d/bridge-challenge.md`.
- **Kept in one commit** (`feat(bridge): …`), so it can be reverted alone.

## D2. The proof: HMAC-SHA256 over the add-on's nonce, a fixed context and the port, asked without the token

- **Decision.** `POST /v1/challenge` with `{"nonce": "<64 lower-case hex characters>"}` (32 bytes from
  `crypto.getRandomValues`, new for every challenge) is answered `200 {"proof": "<64 hex>"}`, where the proof is
  HMAC-SHA256 (RFC 2104) keyed with the pairing token over the text `<nonce>|voice-os-bridge/v1/server-proof|<port>`
  (`voice_os.bridge.proof`). The add-on works out the same value with WebCrypto and compares the two as text, reading
  every character whatever differs (`same` in `background.js`).
- **The challenge is answered without the token**, to callers that pass the Host and Origin checks every route has.
  It has to be: a listener that is sent the token can work out any proof itself, so an add-on that showed its token
  first would learn nothing from the answer. What the route gives away is an HMAC of a caller-chosen 32-byte value
  under a 192-bit key, which tells nothing about the key. It hands out no work and does not count as the add-on being
  connected (pinned). Every other route checks the token exactly as before.
- **The port is part of what is proved** (the pairing line is "port token"; the proof covers both). Without it, a
  program on the add-on's port could pass the add-on's nonce on to the real Voice OS on another port and hand back its
  answer; `fetch` would even do that by itself on a `307` redirect (seen in a spike: node's fetch re-posts the body).
  With the port in the message that answer is the proof for the other port, and the add-on refuses it. The add-on's
  requests also say `redirect: "error"`.
- **Asked twice per page.** Before each poll (so the token goes only to a listener that just proved itself) and again
  just before a page's report is posted (the proof before the poll can be 20 seconds old by then: the long poll).
- **Alternatives.** (a) Send the token with the challenge: defeats it, as above. (b) One proof per Firefox session,
  remembered: a listener that took the port later would be trusted on the old proof. (c) The proof inside the poll's
  answer: the poll carries the token, so the token would still go out first. (d) No token on the wire at all (every
  request signed, protocol version 2): the complete answer, but the server would have to drop the token check that the
  owner's present add-on needs; see the finding in D4.
- **Evidence.** `tests/test_bridge.py::ChallengeTests`, `tests/test_addon_js.py::ChallengeTests` (test log).

## D3. How the add-on says why

- **Decision.** One sentence in `browser.storage.local` under `status`, written only when it changes, shown by the
  options page after the pairing line and refreshed while the page is open (`storage.onChanged`). Save and Forget
  clear it, so a new pairing line never shows the old line's state.
- **Alternatives.** A toolbar badge or a notification: each needs a new manifest key or permission, and a new add-on
  permission is the owner's decision. The background page's console: nobody looks there.
- **Nothing secret is written.** The sentences hold the listener's HTTP status at most; no token, nonce or proof goes
  to storage or the console (pinned in `tests/test_addon_js.py`), and the server logs nothing (pinned in
  `tests/test_bridge.py`).
- **The manifest's version** goes from 0.2.2 to 0.3.0 so the reloaded add-on can be told from the old one in
  about:addons. Its permissions are unchanged (pinned).

## D4. Finding kept open: the token still travels after the proof

After a proof the add-on sends the token with the poll and with the result, as the server's check needs (and as the
owner's present add-on does). A program that takes the port in the instant between a proof and the next request would
see it: the real Voice OS has to stop exactly then, and the program has to be waiting for the port. Closing it means
signing each request instead of sending the token, and a server that no longer accepts the token alone, which would
cut off the add-on the owner runs today. Proposed for after he has reloaded it: protocol version 2 (signed poll and
result, the token check dropped). Recorded as `bridge-token-on-the-wire-after-proof` in the batch result.

## D5. The Bridge server serves at most 32 connections at once (FINAL_SECURITY_REVIEW S11)

- **Decision.** `voice_os.bridge._Server`, a `ThreadingHTTPServer` with a `BoundedSemaphore(MAX_CONNECTIONS = 32)`
  taken without waiting in `process_request` and given back when the connection's thread ends: the same code as
  `voice_os.console.server.ConsoleServer` (review of fb898c3). A connection over the cap is closed at once and never
  given a thread; the ones served keep working, and a place is free again when one of them ends. Its own commit,
  after the challenge (the coordinator's instruction of 2026-11-25).
- **Why 32.** The add-on holds one connection at a time (the long poll, then the challenge and the result); 32 is the
  console's number, so the two loopback servers have one rule. Before, each connection was a thread for up to
  `HANDLER_SECONDS` (30 s) with no limit, inside Voice OS, before any token check.
- **Alternatives.** A cap per client address (all callers are 127.0.0.1, so it is the same cap); a shorter
  `HANDLER_SECONDS` (does not bound the count, and the long poll needs 20 s).
- **For the person.** Nothing changes: the add-on never comes near the cap. No tier, question or phrase changes.
- **Evidence.** `tests/test_bridge.py::ConnectionCapTests::test_a_connection_over_the_cap_is_closed_and_the_others_keep_working`.

## D6. The pairing and target-identity audit (the owner's directive, P0 item 6): what holds, and its tests

Read: `src/voice_os/bridge.py` (`ensure_token`, `BrowserBridge._local`, `_allowed`, `_handle`, `snapshot`,
`BridgedScreen._snapshot`), `browser-extension/voice-os-bridge/background.js` and `options.js`, at 1cbd8cbf.
Every property below held; the ones no test named are now pinned (tests only, one commit). Nothing needed a fix
beyond the challenge (D2) and the connection cap (D5).

| Property | Where | Test |
|---|---|---|
| Loopback only; Host names 127.0.0.1 or localhost with this port (no DNS rebinding) | `bridge.py` `_local` | `BridgeTests::test_requests_without_the_token_…`, `test_the_server_listens_on_loopback_only`; new `PairingAuditTests::test_the_result_route_checks_host_origin_and_token_as_the_poll_does` (no port, another port, a look-alike host) |
| No web page, file or sandboxed page (Origin `null`) reaches a route | `_local` | same new test (poll and result); the challenge in `ChallengeTests` |
| The token: constant-time compare, in the header only (never the address), file mode 600 | `_allowed`, `ensure_token` | `test_the_pairing_token_is_private_and_kept`; new `test_the_token_is_never_taken_from_the_address`; wrong case and one character short refused (new) |
| The server proves the token to the add-on, over a fresh nonce, before the token or a page leaves | D2 | `ChallengeTests` (both files) |
| A result answers one open question, once: a replayed result (same id, another page) is refused | `_handle` (`409`) | new `PairingAuditTests::test_a_result_is_taken_once_and_a_replayed_one_is_refused` |
| A late result (its question timed out) is refused and never fills the next question | `snapshot`, `_handle` | new `test_a_late_result_is_refused_and_never_answers_the_next_question`; `test_a_result_must_answer_a_question_that_is_still_open` (made-up id) |
| The add-on answers only "snapshot" and "text", and only a job with a string id; each result names its job | `background.js` `KINDS`, `serve` | new `tests/test_addon_js.py::TargetTests` (two tests) |
| A report for another tab, another window, another Firefox window or a private window is not used | `BridgedScreen._snapshot` | `tests/test_bridge_protocol.py` (`test_a_report_for_another_tab_…`, `…_another_window_…`, `…_private_window_…`, `…_title_only_begins_…`) |
| A navigated page: the report is the page in the tab when the add-on answers; Voice OS reads the window's title first and refuses a report whose title is not the window's, and the click path re-reads the controls just before it clicks | `_snapshot`; `voice_os.clicks` | `test_a_report_for_another_page_falls_back_…`, `test_a_control_that_moved_before_the_click_is_not_clicked` |

Kept open (findings, not fixed here): D4 (`bridge-token-on-the-wire-after-proof`); the add-on keeps the token in
`browser.storage.local`, readable by any program running as the owner, the same boundary as
`state/browser-bridge.token` (mode 600), so no change.

## D7. A field's character limit and focus in the snapshot (base SPEC-8.6, the snapshot part only)

- **Decision.** The add-on's page script adds `limit` to a text field (an `input` or a `textarea` whose role is
  textbox or searchbox) when the page sets `maxlength` to a plain count from 1 to 1,000,000, and `focused: true` to
  the control that is `document.activeElement`. `voice_os.bridge.Element` gains `limit: int = 0` and
  `focused: bool = False`; `parse_snapshot` checks both (an integer in range, a boolean) and refuses the report whole
  otherwise, as for every other field. The field's label was already its `name` (label, aria-label, placeholder or
  title; never its value), so nothing new is read for it. Its own commit.
- **Not done here (another batch's):** giving the label and the limit to the model and trimming or refusing an
  answer over the limit (`ptt.py`, `tests/test_dictation.py`); `ptt.py` is not touched.
- **Alternatives.** A `contenteditable` region's limit: the page has no standard attribute for it, so none is
  guessed. Sending `limit: 0` on every control: larger reports for no gain; absent means none.
- **For the person.** Nothing changes until a later batch uses the fields. An add-on from before 0.3.0 sends neither,
  read as 0 and False.
- **Evidence.** `tests/test_addon_js.py::FieldFactsTests`, `tests/test_bridge_protocol.py::FieldFactsTests`.
