"""Relatório de compatibilidade sem abrir dispositivos ou instalar pacotes."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from robojon import diagnostics as diag, runtime as rt


class DiagnosticTests(unittest.TestCase):
    def test_opengl(self):
        output = "direct rendering: Yes\nOpenGL renderer string: "
        self.assertEqual(diag._opengl(output + "llvmpipe (LLVM 18.0)"), "software")
        self.assertEqual(diag._opengl(output + "virgl"), "virtual")
        self.assertEqual(diag._opengl(output + "Intel Arc\n    Accelerated: yes"), "hardware")
        self.assertEqual(diag._opengl(output + "GeForce\nOpenGL vendor string: NVIDIA Corporation"), "hardware")
        self.assertEqual(diag._opengl(output + "unknown"), "aceleração não confirmada")
        self.assertEqual(diag._opengl(""), "indisponível")

    def test_vulkan(self):
        types = "    deviceType = PHYSICAL_DEVICE_TYPE_"
        self.assertEqual(diag._vulkan(types + "CPU"), "software")
        self.assertEqual(diag._vulkan(types + "VIRTUAL_GPU"), "virtual")
        for gpu in ("INTEGRATED_GPU", "DISCRETE_GPU"):
            self.assertEqual(diag._vulkan(types + "CPU\n" + types + gpu), "hardware disponível")
        self.assertEqual(diag._vulkan("Vulkan Instance Version: 1.4.0"), "indisponível")

    def test_packages_require_loader_and_match_architecture(self):
        result = list(diag._packages(
            "libgl1-mesa-dri amd64 installed\nmesa-vulkan-drivers amd64 installed\n"
            "libgl1-mesa-dri i386 config-files\nlibvulkan1 i386 installed\n"
            "libglx-nvidia0 i386 installed\nnvidia-vulkan-icd i386 installed"
        ))
        self.assertEqual(result, [
            "Mesa   64 bits    OpenGL sim    Vulkan não",
            "Mesa   32 bits    OpenGL não    Vulkan não",
            "NVIDIA 64 bits    OpenGL não    Vulkan não",
            "NVIDIA 32 bits    OpenGL sim    Vulkan sim",
        ])
        self.assertIn("indisponíveis", next(diag._packages("")))

    def test_udev_and_access(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for number, kind in enumerate(("KEYBOARD", "JOYSTICK", "JOYSTICK")):
            event = root / f"event{number}"
            event.mkdir()
            (event / "dev").write_text(f"13:{number}\n")
            (root / f"c13:{number}").write_text(f"E:ID_INPUT_{kind}=1\n")
        with patch.object(diag.os, "access", side_effect=[True, False]):
            self.assertTrue(diag._controllers(root, root, root).startswith("1 de 2"))
        self.assertIn("indisponível", diag._controllers(root, root / "missing"))

    @patch.object(subprocess, "run")
    def test_timeout_and_missing_tool(self, run):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("glxinfo", 5),
                      subprocess.CalledProcessError(1, "glxinfo")):
            run.side_effect = error
            self.assertEqual(diag._query("glxinfo", "-B"), "")
            self.assertEqual(run.call_args.kwargs["timeout"], 5)
            self.assertEqual(run.call_args.kwargs["stderr"], subprocess.DEVNULL)

    def test_report_hybrid_graphics_and_privacy(self):
        hardware = rt.Hardware("CPU", 8, 16, (rt.GPU("GeForce", "NVIDIA", "nvidia", 8),))
        output = (
            "OpenGL renderer string: Mesa\nAccelerated: yes\nOpenGL core profile version string: 4.6.0\n",
            "Vulkan Instance Version: 1.4.0\nGPU0:\n apiVersion = 1.2.3\n"
            " deviceType = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU\n deviceUUID = PRIVATE\n"
            "GPU1:\n apiVersion = 1.3.0\n deviceType = PHYSICAL_DEVICE_TYPE_CPU\n",
            "PRIVATE amd64 installed",
        )
        self.enterContext(patch.object(diag, "_query", side_effect=output))
        self.enterContext(patch.object(rt, "detect", return_value=hardware))
        self.enterContext(patch.object(rt, "_steam_launcher", return_value=("/PRIVATE/steam",)))
        self.enterContext(patch.object(rt, "which_tool", return_value=None))
        self.enterContext(patch.object(diag, "_controllers", return_value="sem dados"))
        self.enterContext(patch.object(diag.system, "volume", return_value=0))
        report = "\n".join(diag.report())
        for text in ("GeForce", "robojon-nvidia --check", "OpenGL 4.6", "Vulkan 1.2", "0%", "Steam"):
            self.assertIn(text, report)
        self.assertNotIn("PRIVATE", report)
