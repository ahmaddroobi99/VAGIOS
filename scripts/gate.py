"""The development gate (docs/process/PS2_WORKFLOW.md): run it before every commit.

    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py                 # every check, against the fork point; its one pytest is the contract tests
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --targeted      # and pytest on the tests importing a changed module
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --fix           # ruff's safe fixes and the catalog, then judge again
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --base 2983a55 --json
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --history       # rounds to approval and β^N per batch
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --committed     # review, integration: HEAD alone, fails on it
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --integrator --collect   # docs/log.d into the logs

The default gate runs no pytest but the contracts check (C1.5): the action contracts' conformance, decision table, tier
pins and audit keys, the owner table and its ratchets (voice_os.devgate.CONTRACT_TESTS), under the shared lock.

Exit 0 when no check that ran found a violation (advisories do not fail), 1 when one did (each is printed with its
fix), 2 on a usage error. The logic is voice_os.devgate, devgit and devlogs (checked by mypy --strict src).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voice_os.devgate import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
