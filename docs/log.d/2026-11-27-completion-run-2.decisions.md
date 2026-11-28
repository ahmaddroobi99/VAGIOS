# Decisions — completion-run-2 — 2026-11-27

Branch `integrate/finish-2026-11-22`, the integrator's entries after the first commit of the day
(`2026-11-27-completion-run.decisions.md` holds D1 and D2; an entry file is not changed once it is committed).

## D3. bridge-challenge is merged as reviewed; what its reviewers left for later

- Decision: merged at 3e04996b. Both reviewers approved; their twelve notes are low or info and none blocks.
- The add-on's version moved from 0.2.2 to 0.3.0 in `manifest.json`, whose permissions did not change (pinned by
  `test_the_check_needs_no_new_permission`). The batch's task excluded "manifest.json permissions", not the file:
  the version edit is within it. Both reviewers asked; this is the answer.
- For a later batch (recorded, not done): Forget pairing during a long poll does not stop the page already being
  read (S1); the add-on's fetches do not set `credentials: "omit"` (S2, browser behaviour not confirmed); a storage
  or WebCrypto error at the first proof stops the add-on until it is reloaded, failing closed (S3, C4); `options.js`
  and the add-on's limit bounds have no test (S6, C2, C5); the replay audit test does not reach the guard it names
  (C1). The token still travels with poll and result after a proof (the batch's decision D4): protocol v2, once
  the add-on in Ahmad's Firefox is 0.3.0 or newer.
- For the batch that will use the new `Element.limit` and `Element.focused`: both come from the page, so they are
  hints only (never choose the field to type into from `focused`; never shorten a drafted answer to `limit`).
- Not updated here, left for the requirements pass of the release documents: `docs/aios/requirements/p7-p8.md`
  still reads NFR-002.3 as missing (met by 5fc8b9b5), and `docs/PHASE7_SECURITY_REVIEW.md` still lists
  "addon-trusts-any-listener" as open.
- The two wrong-time rows of that batch's test log stay as written (append-only); its gate4 row is added to this
  batch's test log instead.
- Evidence: `state/verification/mission-2026-11-25/bridge-challenge/review-r1-security.json`,
  `review-r1-correctness.json`, `result.json`.

## D4. The independent panel's findings become fix batches, most serious first

- Decision: of the 21 findings of 2026-11-27 (lenses: the voice-to-action path, reliability, the person's path),
  the ones on the way from install to a first spoken command are fixed first, each in a reviewed batch from the
  candidate: first-run (install and autostart refuse without the `.venv`; `check` fails without the speech
  recognizer; the acceptance script's exit code), mic-lost (a lost microphone is noticed, retried with a pause and
  said; an error in a hands-free turn is said), docs-first-run (one ordered install procedure; stale sections;
  the limits name the requests that have no capability).
- Planned and not started: key presses whose effect is not seen are recorded as verified; a timed-out step that
  may have finished is offered for a resume; quitting can orphan a helper that ignores SIGTERM; `check` by area
  with a status per line; a test of the window's composition root; opening a terminal in a folder and copying a
  file have no capability.
- Reason: none is release-blocking by the panel's definition, and the budget of the day does not cover all.
- Evidence: `state/verification/mission-2026-11-25/panel/<lens>/result.json`.
