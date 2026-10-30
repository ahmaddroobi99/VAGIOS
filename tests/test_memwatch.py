"""Memory samples from a fake /proc, the size-capped log, and its summary."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from voice_os.memwatch import Sample, record, sample, summary


def _proc(root: Path, tree: dict[int, tuple[int, list[int]]], available: int, swap: int) -> Path:
    (root / "meminfo").write_text(
        f"MemTotal:        7792284 kB\nMemAvailable:    {available} kB\nSwapFree:        {swap} kB\n", encoding="ascii"
    )
    for pid, (rss, children) in tree.items():
        task = root / str(pid) / "task" / str(pid)
        task.mkdir(parents=True)
        (root / str(pid) / "status").write_text(f"Name:\tpython\nVmRSS:\t  {rss} kB\n", encoding="ascii")
        (task / "children").write_text(" ".join(str(child) for child in children), encoding="ascii")
    return root


class MemoryTests(unittest.TestCase):
    def test_sample_counts_voice_os_and_every_helper_once(self):
        with tempfile.TemporaryDirectory() as folder:
            proc = _proc(Path(folder), {10: (241352, [11, 12]), 11: (135632, [13]), 12: (2300, []), 13: (50000, [])}, 2600000, 1200000)
            item = sample(10, proc, clock=0)
        self.assertEqual((item.rss_kib, item.helpers_kib), (241352, 135632 + 2300 + 50000))
        self.assertEqual((item.available_kib, item.swap_free_kib), (2600000, 1200000))
        self.assertFalse(item.low)
        self.assertTrue(Sample("t", 1, 0, 300 * 1024, 0).low)

    def test_a_vanished_helper_is_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            proc = _proc(Path(folder), {10: (1000, [99])}, 500000, 0)
            self.assertEqual(sample(10, proc, clock=0).helpers_kib, 0)

    def test_log_rolls_over_and_summary_finds_the_extremes(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "logs" / "memory.log"
            self.assertEqual(summary(log), "There is no memory log yet.")
            record(log, Sample("2026-10-30T13:00:00", 240000, 130000, 2600000, 1200000))
            record(log, Sample("2026-10-30T13:01:00", 250000, 140000, 380000, 0))
            record(log, Sample("2026-10-30T13:02:00", 245000, 130000, 2500000, 900000))
            self.assertEqual(
                summary(log),
                "3 samples from 2026-10-30T13:00:00 to 2026-10-30T13:02:00. "
                "Voice OS with its helpers peaked at 380 MiB at 2026-10-30T13:01:00. "
                "Least memory available: 371 MiB at 2026-10-30T13:01:00.",
            )
            record(log, Sample("2026-10-30T13:03:00", 1, 1, 1, 1), limit=10)
            self.assertTrue(log.with_name("memory.log.1").exists())
            self.assertEqual(len(log.read_text(encoding="ascii").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
