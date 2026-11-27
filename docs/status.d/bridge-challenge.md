# bridge-challenge (W2-C of the completion run, 2026-11-25)

Branch `feat/bridge-challenge` from `integrate/finish-2026-11-22` 6a0f4532. Decisions and test log:
`docs/log.d/2026-11-26-bridge-challenge.decisions.md`, `docs/log.d/2026-11-26-bridge-challenge.testlog.md`.

## Checklist (requirement → tests)

- [x] p7-p8 NFR-002.3, the server proves the pairing token before the add-on sends anything (finding
  `addon-trusts-any-listener`) → `tests/test_bridge.py::ChallengeTests` (6 tests: the proof over a fresh nonce,
  wrong or replayed proofs, asked without the token and giving nothing else, nonce shape and size, the old add-on
  still served, nothing logged), `tests/test_addon_js.py::ChallengeTests` (12 tests: no page data before the proof,
  an old server refused with a reason, wrong/replayed/relayed proofs, nothing on the port, the proof asked again
  before the page leaves, state written only on change, no secret stored or logged, paired port and no redirect,
  the same proof on both sides, the comparison reads every character, the reloaded add-on with the real server over
  HTTP, no new permission). Add-on 0.3.0. MANUAL-PENDING: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-1.1a.
- [x] FINAL_SECURITY_REVIEW S11, cap the Bridge server's concurrent connections (coordinator's extra item; 32, as the
  console) → `tests/test_bridge.py::ConnectionCapTests::test_a_connection_over_the_cap_is_closed_and_the_others_keep_working`.
- [x] Pairing and target-identity audit (directive P0-6; decisions D6: every property held, the unpinned ones
  pinned) → `tests/test_bridge.py::PairingAuditTests` (4), `tests/test_addon_js.py::TargetTests` (2).
- [x] base SPEC-8.6, snapshot part (decisions D7: a field's `limit` from `maxlength` and `focused`; its label is its
  name) → `tests/test_addon_js.py::FieldFactsTests` (2), `tests/test_bridge_protocol.py::FieldFactsTests` (2). The use of
  the limit (`ptt.py`) is another batch's.

## Open findings

- `bridge-token-on-the-wire-after-proof` (decisions D4): after a proof the token still travels with poll and
  result. Closing it is protocol version 2 (signed requests), after the owner has reloaded the add-on.

## Next step

Every item of the section is done. For the integrator: the runbook wording in the batch's result.json
(`docs/runbooks/bridge-not-paired.md` is not at this branch's base); HW-1.1a needs Ahmad's Firefox.
