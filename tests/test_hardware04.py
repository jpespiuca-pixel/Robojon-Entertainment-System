"""Detecção de hardware sem acesso a GPUs, drivers ou serviços reais."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from robojon import runtime as rt


class HardwareTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = self.root / "pci.ids"
        self.db.write_text("1002  AMD\n\t1234  Radeon\n10de  NVIDIA\n\t1234  GeForce\n"
                           "8086  Intel\n\t56A0  Intel Arc\n")

    def device(self, address, vendor, driver):
        path = self.root / "bus/pci/devices" / address
        path.mkdir(parents=True)
        (path / "class").write_text("0x030200")
        (path / "vendor").write_text("0x" + vendor)
        (path / "device").write_text("0x1234")
        (path / "driver").symlink_to(self.root / driver)
        return path

    def test_render_node_only_and_uevent(self):
        gpu = self.root / "class/drm/renderD128/device"
        gpu.mkdir(parents=True)
        (gpu / "uevent").write_text("DRIVER=xe\nPCI_ID=8086:56A0\n")
        self.assertEqual(rt._detect_gpus(self.root, self.db), (rt.GPU("Intel Arc", "Intel", "xe"),))

    def test_legacy_radeon_deduplicates_nodes_and_ignores_audio(self):
        path = self.device("0000:02:00.0", "1002", "radeon")
        audio = self.device("0000:02:00.1", "1002", "snd_hda_intel")
        (audio / "class").write_text("0x040300")
        for node in ("card0", "renderD128"):
            card = self.root / "class/drm" / node
            card.mkdir(parents=True)
            (card / "device").symlink_to(path)
        gpus = rt._detect_gpus(self.root, self.db)
        self.assertEqual(gpus, (rt.GPU("AMD Radeon", "AMD", "radeon"),))
        self.assertEqual(rt.effective_profile(rt.Settings(), rt.Hardware("CPU", 8, 16, gpus)), "balanced")

    @patch("robojon.runtime.shutil.which", return_value="/usr/bin/nvidia-smi")
    @patch("robojon.runtime.subprocess.check_output", return_value=b"8192\n")
    def test_nvidia_memory_per_pci_device(self, query, which):
        for slot, power in (("01", "suspended"), ("04", "active")):
            path = self.device(f"0000:{slot}:00.0", "10DE", "nvidia")
            (path / "power").mkdir()
            (path / "power/runtime_status").write_text(power)
        cards = rt._detect_gpus(self.root, self.db)
        self.assertEqual([gpu.vram_gib for gpu in cards], [0, 8])
        self.assertEqual(cards[1].name, "NVIDIA GeForce")
        query.assert_called_once()
        self.assertIn("0000:04:00.0", query.call_args.args[0])
        self.assertIn("timeout", query.call_args.kwargs)

    def test_unreliable_vram_does_not_promote(self):
        path = self.device("0000:01:00.0", "10de", "nvidia")
        (path / "power").mkdir()
        (path / "power/runtime_status").write_text("active")
        (path / "mem_info_vram_total").write_text("unknown")
        results = [b"N/A", b"8192\n4096\n", OSError(), subprocess.TimeoutExpired("nvidia-smi", 1)]
        with patch.object(rt.shutil, "which", return_value="/usr/bin/nvidia-smi"), \
             patch.object(rt.subprocess, "check_output", side_effect=results):
            for result in results:
                with self.subTest(result=result):
                    gpu, = rt._detect_gpus(self.root, self.db)
                    self.assertEqual(gpu.vram_gib, 0)

    def test_hybrid_mode_is_conservative_in_both_orders(self):
        integrated = rt.GPU("Intel UHD", "Intel", "i915")
        dedicated = rt.GPU("AMD Radeon", "AMD", "amdgpu", 12)
        for pair in ((integrated, dedicated), (dedicated, integrated)):
            hw = rt.Hardware("CPU", 16, 32, pair)
            self.assertEqual(rt.effective_profile(rt.Settings(), hw), "balanced")
            self.assertEqual(rt.effective_profile(rt.Settings("performance"), hw), "performance")
        alone = rt.Hardware("CPU", 16, 32, (dedicated, rt.GPU("NVIDIA", "NVIDIA", "")))
        self.assertEqual(rt.effective_profile(rt.Settings(), alone), "performance")

    def test_session_memory_respects_parent_cgroup(self):
        proc = self.root / "proc"
        (proc / "self").mkdir(parents=True)
        (proc / "meminfo").write_text(f"MemTotal: {32 * 2**20} kB\n")
        group = self.root / "cgroup"
        (group / "user/session").mkdir(parents=True)
        (proc / "self/cgroup").write_text("0::/user/session\n")
        (group / "user/session/memory.max").write_text("max")
        limit = group / "user/memory.max"
        limit.write_text(str(4 * 2**30))
        self.assertEqual(rt._ram_gib(proc, group), 4)
        limit.write_text(str(64 * 2**30))
        self.assertEqual(rt._ram_gib(proc, group), 32)

    def test_detect_when_affinity_and_primary_database_unavailable(self):
        with patch.object(rt, "PCI_DATABASES", (self.root / "missing", self.db)), \
             patch.object(rt.os, "sched_getaffinity", side_effect=OSError()), \
             patch.object(rt.os, "cpu_count", return_value=None), \
             patch.object(rt, "_detect_gpus", return_value=()) as detect:
            self.assertEqual(rt.detect().threads, 1)
            detect.assert_called_once_with(Path("/sys"), self.db)
