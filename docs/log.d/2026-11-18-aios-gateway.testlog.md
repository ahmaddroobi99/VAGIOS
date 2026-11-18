# Test log — aios-gateway (RFC-01 A1–A5, C2 events), 2026-11-18

Branch `feat/aios-gateway` from `3651fb2`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Every pytest and mypy run
outside the gate under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`; `scripts/gate.py --targeted` takes
the lock itself.

| When | Command | Result |
|---|---|---|
| unit 0, inventory (docs only) | `scripts/gate.py --targeted` | PASS (exit 0; 55 advisories: other batches' record names, uncertified base) |
| A1, before the gate | `pytest tests/test_authz.py tests/test_m2.py tests/test_approvals.py tests/test_c0_ratchets.py` | FAIL as found: 1 failed, 57 passed — the mode ratchet counted `authz:verdict_for` (gate's body, moved to the leaf) as a new mode check; `CENTRAL_RULE` names it as the policy's own rule |
| A1 | same files plus `tests/test_c1_owners.py tests/test_c1_contracts.py` | PASS, 96 passed, 1525 subtests |
| A1 | `mypy --strict src/voice_os/authz.py src/voice_os/policy.py` | PASS |
| A1 | `scripts/gate.py --targeted` | first FAIL (categories: `tests/test_authz.py` in no category of `scripts/test_report.py`; added to "safety"), then PASS (exit 0, every check) |
