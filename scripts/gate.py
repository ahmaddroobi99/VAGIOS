"""The development gate (docs/process/PS2_WORKFLOW.md): run it before every commit.

    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py                 # every check but pytest, against the fork point
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --targeted      # and pytest on the tests importing a changed module
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --fix           # ruff's safe fixes and the catalog, then judge again
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --base 2983a55 --json
    /home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --history       # rounds to approval and β^N per batch

Exit 0 when no check that ran found a violation, 1 when one did (each is printed with its fix), 2 on a usage error.
The logic is voice_os.devgate (checked by mypy --strict src).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voice_os.devgate import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
