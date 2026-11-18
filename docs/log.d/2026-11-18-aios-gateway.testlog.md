# Test log — aios-gateway (RFC-01 A1–A5, C2 events), 2026-11-18

Branch `feat/aios-gateway` from `3651fb2`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Every pytest and mypy run
outside the gate under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`; `scripts/gate.py --targeted` takes
the lock itself.

| When | Command | Result |
|---|---|---|
| unit 0, inventory (docs only) | `scripts/gate.py --targeted` | PASS (exit 0; 55 advisories: other batches' record names, uncertified base) |
