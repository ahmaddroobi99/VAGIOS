"""Every recorded phrase still means what it meant (tests/fixtures/parse-golden.json, scripts/parse_golden.py).

New commands may add phrases; they may not quietly take over an older one. A deliberate change edits the recorded
entry and gives the reason in docs/DECISIONS.md.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

GOLDEN = Path(__file__).resolve().parent / "fixtures" / "parse-golden.json"


class GoldenParseTests(unittest.TestCase):
    def test_recorded_phrases_parse_as_recorded(self):
        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        from parse_golden import record

        recorded = json.loads(GOLDEN.read_text(encoding="utf-8"))
        changed = {phrase: (expected, record(phrase)) for phrase, expected in recorded.items()
                   if record(phrase) != expected}
        self.assertEqual(changed, {}, "phrases that now mean something else: " + ", ".join(sorted(changed)[:20]))


if __name__ == "__main__":
    unittest.main()
