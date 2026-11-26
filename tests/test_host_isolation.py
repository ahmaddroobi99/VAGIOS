"""The machine the suite runs on never decides a test (tests/conftest.py, `_host_memory_is_roomy`).

`memwatch.launch_headroom` falls back to the real /proc when a context names no proc, and refuses a large start when
memory and swap are both nearly used. On 2026-11-23 the gate failed in tests/test_m3.py, tests/test_ws_persistence.py
and tests/test_ws_recovery.py only while this laptop's free swap was under 25 %: their fake Firefox was "not opened".
A test that wants a tight machine passes its own folder (tests/test_memwatch.py), and that folder is read as it is.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from voice_os import memwatch


def _tight(folder: str) -> Path:
    root = Path(folder)
    (root / "meminfo").write_text("MemTotal:        7792284 kB\nMemAvailable:    921600 kB\n"
                                  "SwapTotal:       12288000 kB\nSwapFree:        1536000 kB\n", encoding="ascii")
    return root


class HostMemoryTests(unittest.TestCase):
    def test_the_real_proc_reads_as_a_roomy_machine_whatever_the_host_has(self):
        figures = memwatch._meminfo(Path("/proc"))
        real = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines())
        # The stand-in, not this machine: the host's own MemTotal is never the round figure.
        self.assertNotEqual(figures["MemTotal"], int(real["MemTotal"].split()[0]))
        self.assertGreater(figures["SwapFree"], memwatch.SWAP_FLOOR * figures["SwapTotal"])
        self.assertGreater(figures["MemAvailable"] - max(memwatch.START_MIB.values()) * 1024,
                           memwatch.MEM_FLOOR * figures["MemTotal"])

    def test_no_large_start_is_refused_for_the_hosts_memory(self):
        for app in memwatch.START_MIB:
            with self.subTest(app=app):
                self.assertEqual(memwatch.launch_headroom(app), "")
                self.assertEqual(memwatch.launch_headroom(app, Path("/proc")), "")
        self.assertEqual(memwatch.launch_headroom("anything", need_mib=4000), "")

    def test_a_tests_own_folder_is_still_read_as_it_is(self):
        with tempfile.TemporaryDirectory() as folder:
            said = memwatch.launch_headroom("firefox", _tight(folder))
        self.assertTrue(said.startswith("it needs about 800 MB and only 900 MB of memory is free"), said)

    def test_a_sample_of_the_real_proc_still_reads_a_process(self):
        # Only the memory totals are stood in for; the rest of /proc is the machine's.
        import os

        self.assertGreater(memwatch.sample(os.getpid()).rss_kib, 0)


if __name__ == "__main__":
    unittest.main()
