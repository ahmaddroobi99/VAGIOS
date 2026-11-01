"""Memory samples from a fake /proc, the size-capped log, and its summary."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from voice_os.memwatch import Sample, other_runtimes, record, runtime_name, sample, summary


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


class RuntimeTests(unittest.TestCase):
    def test_assistant_runtimes_are_named_and_shells_are_not(self):
        self.assertEqual(runtime_name(["/home/a/.runtime/ollama/lib/ollama/llama-server", "--model", "x"]), "llama-server (local model)")
        self.assertEqual(runtime_name(["/home/a/AIOS-main (2)/.venv/bin/python", "-m", "runtime.launch"]), "AIOS-main (2) runtime.launch")
        self.assertEqual(runtime_name(["/home/a/OS/.venv/bin/python", "-m", "voice_os"]), "Voice OS")
        self.assertEqual(runtime_name(["/usr/bin/zsh", "-c", "pgrep voice_os; python -m voice_os"]), "")
        self.assertEqual(runtime_name(["/usr/bin/python3", "-m", "http.server"]), "")
        self.assertEqual(runtime_name([]), "")

    def test_other_runtimes_skip_this_process(self):
        with tempfile.TemporaryDirectory() as folder:
            proc = _proc(Path(folder), {10: (1000, []), 20: (2000, []), 30: (3000, [])}, 1, 1)
            (proc / "10" / "cmdline").write_bytes(b"/x/.venv/bin/python\0-m\0voice_os\0")
            (proc / "20" / "cmdline").write_bytes(b"/x/.venv/bin/python\0-m\0voice_os\0")
            (proc / "30" / "cmdline").write_bytes(b"/usr/bin/llama-server\0--model\0m\0")
            self.assertEqual(other_runtimes(10, proc), [(20, "Voice OS", 2000), (30, "llama-server (local model)", 3000)])


class HearingTests(unittest.TestCase):
    class Ears:
        def transcribe(self, audio, grammar=None):
            return "open firefox" if grammar is not None else "open fire fox"

    def test_the_report_names_level_clipping_and_both_passes(self):
        import math
        import struct

        from voice_os.listen import hearing_report

        tone = struct.pack("<16000h", *(int(3000 * math.sin(index / 5)) for index in range(16000)))
        lines = hearing_report(tone, self.Ears(), clock=iter(range(10)).__next__)
        self.assertTrue(lines[0].startswith("Recorded 1.0 s. Level 2121 RMS, peak 2999, clipped 0.0%: usable."), lines[0])
        self.assertEqual(lines[1], "Command pass (1.00 s): open firefox -> open_app")
        self.assertEqual(lines[2], "Free pass (1.00 s): open fire fox")
        self.assertIn("muted", hearing_report(bytes(3200), self.Ears(), clock=iter(range(10)).__next__)[0])
        self.assertEqual(hearing_report(b"", self.Ears()), ["Nothing was recorded. Check that the microphone is not muted."])


if __name__ == "__main__":
    unittest.main()


def _meminfo(folder: str, available_mib: int, swap_free_mib: int, swap_total_mib: int = 12000) -> Path:
    root = Path(folder)
    (root / "meminfo").write_text(
        f"MemTotal:        7792284 kB\nMemAvailable:    {available_mib * 1024} kB\n"
        f"SwapTotal:       {swap_total_mib * 1024} kB\nSwapFree:        {swap_free_mib * 1024} kB\n", encoding="ascii")
    return root


class HeadroomTests(unittest.TestCase):
    def test_a_large_start_is_refused_only_when_memory_and_swap_are_both_nearly_used(self):
        from voice_os.memwatch import launch_headroom

        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(launch_headroom("firefox", _meminfo(folder, 1800, 9000)), "")
            # Little memory, but plenty of swap: earlyoom waits for both, so the start goes ahead.
            self.assertEqual(launch_headroom("firefox", _meminfo(folder, 900, 9000)), "")
            said = launch_headroom("firefox", _meminfo(folder, 900, 1500))
            self.assertTrue(said.startswith("it needs about 800 MB and only 900 MB of memory is free"), said)
            self.assertIn("ended the whole desktop session", said)
            self.assertTrue(launch_headroom("vscode", _meminfo(folder, 1500, 0, 0)))
            # Small programs are never checked.
            self.assertEqual(launch_headroom("mousepad", _meminfo(folder, 100, 0)), "")

    def test_the_actor_refuses_a_new_firefox_but_still_brings_an_open_one_forward(self):
        from tests.test_controls import _actor
        from tests.test_dictation import Desk

        with tempfile.TemporaryDirectory() as folder:
            desk = Desk()
            desk.add("voice-os voice-os", "Voice OS")
            spawned: list[tuple[str, ...]] = []
            actor = _actor(desk, spawn=lambda argv: spawned.append(tuple(argv)))
            actor.runtime.proc = _meminfo(folder, 900, 1500)
            said = actor.accept("open firefox")
            self.assertTrue(said.startswith("I did not open Firefox: it needs about 800 MB"), said)
            self.assertEqual(spawned, [])
            self.assertFalse(actor.runtime.audit.records[-1]["verified"])
            desk.order.insert(0, desk.add("Navigator firefox", "Home - Mozilla Firefox"))
            self.assertEqual(actor.accept("open firefox"), "Firefox is open.")

    def test_opening_a_site_with_firefox_closed_is_refused_too_but_a_new_tab_is_not(self):
        from tests.test_controls import _actor
        from tests.test_dictation import Desk

        with tempfile.TemporaryDirectory() as folder:
            desk = Desk()
            desk.add("voice-os voice-os", "Voice OS")
            spawned: list[tuple[str, ...]] = []

            def spawn(argv):
                spawned.append(tuple(argv))
                desk.order.insert(0, desk.add("Navigator firefox", "GitHub - Mozilla Firefox"))

            actor = _actor(desk, spawn=spawn)
            actor.runtime.proc = _meminfo(folder, 900, 1500)
            said = actor.accept("open git hub")
            self.assertTrue(said.startswith("I did not open GitHub: Firefox would have to start, and it needs about 800 MB"),
                            said)
            self.assertEqual(spawned, [])
            # With Firefox open it is a new tab, not a new Firefox, and memory is not the question.
            desk.order.insert(0, desk.add("Navigator firefox", "Home - Mozilla Firefox"))
            actor.accept("open git hub")
            self.assertEqual(spawned[:1], [("firefox", "--new-tab", "https://github.com/")])
