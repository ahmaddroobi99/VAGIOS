"""The host and its tier (aios-spec CAP-0001, REQ-0001.01-.07; docs/aios-requirements/P00-setup/CAP-0001-host-tier.md).

Tier A: a discrete GPU with at least 16 GB of VRAM; Tier B: at least 8 GB and less than 16; Tier C: anything else,
including a discrete GPU whose VRAM cannot be read (said so). An unreadable CPU or memory total assigns no tier.
Every reading is a canned output: no program is started, no file outside this test's folder is read.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

from voice_os import sysinfo
from voice_os.sysinfo import Host, host_lines, inspect_host, sysfs_vram

CPUINFO = "processor\t: 0\nvendor_id\t: GenuineIntel\nmodel name\t: Intel(R) Core(TM) i3-N305\n"
MEMINFO = "MemTotal:        7791700 kB\nMemAvailable:    3600000 kB\n"
INTEL = "0000:00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-N [UHD Graphics] [8086:46d0]\n"
BRIDGE = "0000:00:00.0 Host bridge [0600]: Intel Corporation Device [8086:461c]\n"
NVIDIA = "0000:01:00.0 VGA compatible controller [0300]: NVIDIA Corporation AD102 [GeForce RTX 4090] [10de:2684] (rev a1)\n"
NVIDIA_3D = "0000:01:00.0 3D controller [0302]: NVIDIA Corporation GP108M [GeForce MX150] [10de:1d10] (rev a1)\n"
AMD = ("0000:03:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Navi 21 "
       "[Radeon RX 6800/6800 XT / 6900 XT] [1002:73bf] (rev c1)\n")
GIB = 1024**3


def _smi(mib: int, slot: str = "00000000:01:00.0") -> str:
    """`nvidia-smi --query-gpu=pci.bus_id,memory.total --format=csv,noheader,nounits`."""
    return f"{slot}, {mib}\n"


def _host(lspci: str, *, smi: str = "", vram: Callable[[str], int | None] = lambda _slot: None,
          cpuinfo: str = CPUINFO, lscpu: str = "", meminfo: str = MEMINFO) -> Host:
    return inspect_host(cpuinfo=lambda: cpuinfo, lscpu=lambda: lscpu, meminfo=lambda: meminfo, lspci=lambda: lspci,
                        nvidia_smi=lambda: smi, vram=vram)


class TierTests(unittest.TestCase):
    def test_a_discrete_gpu_with_enough_vram_is_tier_a(self) -> None:
        # nvidia-smi reports a little less than the card's size (16 GB cards: about 16,376 MiB).
        for smi in (_smi(24564), _smi(16376)):
            with self.subTest(smi=smi):
                host = _host(BRIDGE + INTEL + NVIDIA, smi=smi)
                self.assertEqual(host.tier, "A")
                self.assertIn("Tier: A (a discrete GPU with at least 16 GB of VRAM)", host_lines(host))
        # AMD's VRAM comes from sysfs (amdgpu's mem_info_vram_total), by the card's PCI slot.
        host = _host(AMD, vram=lambda slot: 16 * GIB if slot == "0000:03:00.0" else None)
        self.assertEqual(host.tier, "A")
        self.assertIn("Discrete GPU: Advanced Micro Devices, Inc. [AMD/ATI] Navi 21 [Radeon RX 6800/6800 XT / 6900 XT], "
                      "VRAM 16.0 GiB", host_lines(host))

    def test_a_discrete_gpu_with_8_to_16_gb_is_tier_b(self) -> None:
        for mib in (8188, 12282):
            with self.subTest(mib=mib):
                host = _host(INTEL + NVIDIA, smi=_smi(mib))
                self.assertEqual(host.tier, "B")
                self.assertIn("Tier: B (a discrete GPU with at least 8 GB and less than 16 GB of VRAM)",
                              host_lines(host))

    def test_no_discrete_gpu_or_a_small_one_is_tier_c(self) -> None:
        # This laptop: Intel graphics only (AT-0001.01/.02); a machine with no graphics at all; a 2 GB laptop GPU.
        for lspci, smi in ((BRIDGE + INTEL, ""), (BRIDGE, ""), (INTEL + NVIDIA_3D, _smi(2048))):
            with self.subTest(lspci=lspci.splitlines()[-1][:40]):
                host = _host(lspci, smi=smi)
                self.assertEqual(host.tier, "C")
                self.assertIn("Tier: C (no discrete GPU with at least 8 GB of VRAM)", host_lines(host))
        lines = host_lines(_host(BRIDGE + INTEL))
        self.assertEqual(lines, [
            "CPU: Intel(R) Core(TM) i3-N305",
            "RAM: 7.4 GiB",
            "GPU: Intel Corporation Alder Lake-N [UHD Graphics] (integrated)",
            "Discrete GPU: none",
            "Tier: C (no discrete GPU with at least 8 GB of VRAM)",
        ])
        self.assertEqual(host_lines(_host(BRIDGE))[2:4], ["GPU: none listed", "Discrete GPU: none"])

    def test_unreadable_vram_gives_c(self) -> None:
        host = _host(INTEL + NVIDIA, smi="")
        self.assertEqual(host.tier, "C")
        lines = host_lines(host)
        self.assertIn("Discrete GPU: NVIDIA Corporation AD102 [GeForce RTX 4090], VRAM unreadable", lines)
        self.assertIn("Tier: C (the VRAM could not be read)", lines)
        # nvidia-smi output that is not a number is unreadable too.
        self.assertEqual(_host(NVIDIA, smi="00000000:01:00.0, [N/A]\n").tier, "C")

    def test_unreadable_ram_assigns_no_tier(self) -> None:
        host = _host(INTEL + NVIDIA, smi=_smi(24564), meminfo="")
        self.assertIsNone(host.tier)
        lines = host_lines(host)
        self.assertIn("RAM: unreadable", lines)
        self.assertIn("Tier: none (the memory total could not be read)", lines)
        self.assertFalse(any(line.startswith("Tier: A") for line in lines))

    def test_unreadable_cpu_assigns_no_tier(self) -> None:
        host = _host(INTEL, cpuinfo="processor\t: 0\n", lscpu="")
        self.assertIsNone(host.tier)
        self.assertIn("CPU: unreadable", host_lines(host))
        self.assertIn("Tier: none (the CPU model could not be read)", host_lines(host))

    def test_lscpu_names_the_cpu_when_cpuinfo_does_not(self) -> None:
        # /proc/cpuinfo on ARM has no "model name"; lscpu's "Model name" has it.
        host = _host(INTEL, cpuinfo="processor\t: 0\nBogoMIPS\t: 108.00\n",
                     lscpu="Architecture:            aarch64\nModel name:              Cortex-A72\n")
        self.assertEqual(host.cpu, "Cortex-A72")
        self.assertEqual(host.tier, "C")


class ReadOnlyTests(unittest.TestCase):
    """The readers only list: fixed argv, no shell, a time limit; a tool that is not installed is not started."""

    def _record(self, outputs: dict[str, str], installed: bool = True) -> tuple[Host, list[list[str]]]:
        asked: list[list[str]] = []

        def run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            asked.append(list(argv))
            self.assertFalse(kwargs.get("shell", False))
            self.assertLessEqual(kwargs["timeout"], 10)
            return subprocess.CompletedProcess(argv, 0, stdout=outputs.get(argv[0], ""), stderr="")

        with mock.patch.object(sysinfo.subprocess, "run", side_effect=run), \
                mock.patch.object(sysinfo.subprocess, "Popen", side_effect=AssertionError("nothing long-running")), \
                mock.patch.object(sysinfo.shutil, "which",
                                  side_effect=lambda tool: f"/usr/bin/{tool}" if installed else None):
            host = inspect_host(cpuinfo=lambda: "", meminfo=lambda: MEMINFO, vram=lambda _slot: None)
        return host, asked

    def test_the_readers_run_only_listing_commands(self) -> None:
        host, asked = self._record({"lscpu": "Model name: Intel(R) Core(TM) i9-14900K\n", "lspci": NVIDIA,
                                    "nvidia-smi": _smi(24564)})
        self.assertEqual(asked, [
            ["lscpu"],
            ["lspci", "-Dnn"],
            ["nvidia-smi", "--query-gpu=pci.bus_id,memory.total", "--format=csv,noheader,nounits"],
        ])
        self.assertEqual((host.cpu, host.tier), ("Intel(R) Core(TM) i9-14900K", "A"))

    def test_nvidia_smi_is_not_run_without_an_nvidia_card(self) -> None:
        _host_seen, asked = self._record({"lscpu": "Model name: X\n", "lspci": INTEL})
        self.assertEqual([argv[0] for argv in asked], ["lscpu", "lspci"])

    def test_tools_that_are_not_installed_are_not_started(self) -> None:
        host, asked = self._record({}, installed=False)
        self.assertEqual(asked, [])
        self.assertIsNone(host.tier)  # no CPU model could be read

    def test_sysfs_vram_reads_amdgpu_s_file_and_nothing_else(self) -> None:
        root = Path(tempfile.mkdtemp())
        (root / "0000:03:00.0").mkdir()
        (root / "0000:03:00.0" / "mem_info_vram_total").write_text(f"{16 * GIB}\n")
        (root / "0000:04:00.0").mkdir()
        (root / "0000:04:00.0" / "mem_info_vram_total").write_text("garbage\n")
        self.assertEqual(sysfs_vram("0000:03:00.0", root=root), 16 * GIB)
        self.assertIsNone(sysfs_vram("0000:04:00.0", root=root))
        self.assertIsNone(sysfs_vram("0000:05:00.0", root=root))
        # A slot is a PCI address, never a path.
        self.assertIsNone(sysfs_vram("../../etc", root=root))


if __name__ == "__main__":
    unittest.main()
