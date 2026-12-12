"""Exercita o assistente em uma árvore temporária, sem APT real nem sudo."""

import subprocess
import tempfile
import unittest
from pathlib import Path


class NvidiaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        source = (Path(__file__).parents[1] / "image/robojon-nvidia").read_text()
        for path in ("/sys/", "/run/live/", "/proc/cmdline", "/etc/debian_version"):
            source = source.replace(path, str(self.root) + path)
        self.helper = self.root / "helper"
        self.helper.write_text(source)
        self.log = self.root / "requests"
        self.write("proc/cmdline", "quiet")
        self.write("etc/debian_version", "13.8")
        self.add_device("card", "030000", "2484")
        self.add_device("audio", "040300", "1234")
        self.mock("sudo", 'echo "$@" >> "$LOG"')
        self.mock("id", "echo 1000")
        self.mock("uname", "echo 6.12.1-amd64")
        self.mock("findmnt", "echo ext4")
        self.mock("dpkg", 'case "$1" in --print-architecture) echo amd64;; *) echo i386;; esac')
        self.mock("apt-get", '[ "$1" = --simulate ]')
        self.mock("modinfo", '[ "$3" = nvidia-current ]')
        self.mock("mokutil", "exit 1")
        self.mock("nvidia-detect", '[ "$1" = 10de:2484 ] || exit 1; echo "    nvidia-driver"')

    def add_device(self, name, device_class, device_id):
        folder = f"sys/bus/pci/devices/{name}"
        self.write(folder + "/class", "0x" + device_class)
        self.write(folder + "/device", "0x" + device_id)
        self.write(folder + "/vendor", "0x10de")

    def write(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
        return path

    def mock(self, command, script):
        self.write(command, "#!/bin/sh\n" + script + "\n").chmod(0o755)

    def invoke(self, *args, answers="SIM\nSIM\n"):
        return subprocess.run(
            ["/bin/sh", self.helper, *args], input=answers, capture_output=True, text=True,
            env={"PATH": f"{self.root}:/usr/bin:/bin", "LOG": str(self.log)}, timeout=5,
        )

    def test_diagnostics_are_read_only(self):
        for args in ((), ("--check",)):
            result = self.invoke(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("10de:2484", result.stdout)
            self.assertNotIn("1234", result.stdout)
        self.assertFalse(self.log.exists())

    def test_live_secure_boot_unenrolled_and_cancel(self):
        self.assertNotEqual(self.invoke("--install", answers="").returncode, 0)
        self.write("proc/cmdline", "quiet boot=live splash")
        self.assertIn("live", self.invoke("--install").stderr)
        self.write("proc/cmdline", "quiet")
        self.write("sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", "\0" * 4 + "\1")
        self.assertIn("chave DKMS", self.invoke("--install").stderr)
        self.assertFalse(self.log.exists())

    def test_incompatible_second_gpu_blocks_driver(self):
        self.add_device("card2", "030200", "0001")
        result = self.invoke("--install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("10de:0001", result.stderr)
        self.assertNotIn("nvidia-driver", self.log.read_text())

    def test_failed_simulation_or_no_second_consent_blocks_driver(self):
        self.assertNotEqual(self.invoke("--install", answers="SIM\n").returncode, 0)
        self.mock("apt-get", "exit 100")
        self.assertNotEqual(self.invoke("--install").returncode, 0)
        self.assertNotIn("nvidia-driver", self.log.read_text())

    def test_success_requires_matching_headers_and_multilib(self):
        result = self.invoke("--install")
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = self.log.read_text().splitlines()
        self.assertEqual(len(commands), 3)
        self.assertIn("nvidia-detect", commands[1])
        for item in ("linux-headers-6.12.1-amd64", "nvidia-driver-libs:i386", "nvidia-vulkan-icd:i386"):
            self.assertIn(item, commands[2])
        self.assertNotIn(" -y ", commands[2])


if __name__ == "__main__":
    unittest.main()
