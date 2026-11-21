"""NFR-005.2 (docs/PHASE8_REQUIREMENTS.md §9): ptt.py and autopilot.py do not grow during Phase 8.

The budgets are their sizes on integrate/s2 at 2983a55 (1,945 and 1,092 lines). Phase 8 began with 1,987 and 1,159
(a4bf428 and e1b9358); a budget is lowered to the file's size whenever it shrinks, so the slack cannot be spent later.
Code either file gains must first move out of it (Phase 8 moved the plan-step check to voice_os.stepcheck and replaced
the actor's step check with voice_os.runtime.Runtime.spec_for). F1 (2026-11-13) moved "forget my task history" to
voice_os.longtask.LongTasks.offer_forget, so ptt.py's budget is 1,943. I-5 (2026-11-17) moved "cancel the task" to
voice_os.longtask.LongTasks.cancel_task, so it is 1,882. RFC-01 A2 (2026-11-18) built the actor's gateway and wrote the
writer's construction on two lines, so it is 1,878. Stop's two parts (the C2 re-check's N1, 2026-11-18) left Actor.halt a
line shorter, so it is 1,877. RFC-01 A6 (2026-11-18) moved the actor's question and answer to voice_os.questions, so it
is 1,857. GATE-2 step 4 moved the autopilot's observation to voice_os.consent, so it is 1,827. Fix round 1 (H-1) moved the autopilot round to voice_os.consent, so it is 1,822.
"""

from __future__ import annotations

import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src" / "voice_os"
BUDGET = {"ptt.py": 1822, "autopilot.py": 1092}


class SizeBudgetTests(unittest.TestCase):
    def test_ptt_and_autopilot_stay_within_their_line_budgets(self):
        for name, most in BUDGET.items():
            with self.subTest(file=name):
                lines = len((SOURCE / name).read_text(encoding="utf-8").splitlines())
                self.assertLessEqual(lines, most, f"{name} has {lines} lines; move code out before adding")


if __name__ == "__main__":
    unittest.main()
