"""Seleção PRIME com combinações simuladas de GPUs e drivers."""

import unittest

from robojon import graphics
from robojon.runtime import GPU, Hardware


def hardware(*drivers):
    cards = tuple(GPU("GPU", "", driver) for driver in drivers)
    return Hardware("CPU", 4, 8, cards)


class GraphicsTests(unittest.TestCase):
    def test_auto_only_without_compatible_pair(self):
        for drivers in ((), ("xe",), ("nvidia",), ("i915", ""), ("vfio-pci", "nvidia")):
            with self.subTest(drivers=drivers):
                hw = hardware(*drivers)
                self.assertEqual(graphics.modes(hw), ("auto",))
                env = {}
                for mode in ("auto", "mesa", "nvidia", "unknown"):
                    graphics.apply(env, mode, hw)
                self.assertEqual(env, {})

    def test_mesa_pair_including_same_driver_and_nouveau(self):
        for pair in (("amdgpu", "amdgpu"), ("xe", "radeon"), ("i915", "nouveau")):
            with self.subTest(pair=pair):
                hw = hardware(*pair)
                self.assertEqual(graphics.modes(hw), ("auto", "mesa"))
                env = {"DISPLAY": ":0"}
                graphics.apply(env, "mesa", hw)
                self.assertEqual(env, {"DISPLAY": ":0", "DRI_PRIME": "1"})

    def test_nvidia_glx_and_vulkan_in_any_order(self):
        for pair in (("nvidia", "amdgpu"), ("amdgpu", "nvidia")):
            with self.subTest(pair=pair):
                hw = hardware(*pair)
                self.assertEqual(graphics.modes(hw), ("auto", "nvidia"))
                env = {}
                graphics.apply(env, "nvidia", hw)
                self.assertEqual(env, {
                    "__GLX_VENDOR_LIBRARY_NAME": "nvidia",
                    "__NV_PRIME_RENDER_OFFLOAD": "1",
                    "__VK_LAYER_NV_optimus": "NVIDIA_only",
                })

    def test_auto_and_stale_modes_are_ignored(self):
        env = {}
        graphics.apply(env, "auto", hardware("i915", "amdgpu", "nvidia"))
        graphics.apply(env, "mesa", hardware("i915", "nvidia"))
        graphics.apply(env, "nvidia", hardware("i915", "nouveau"))
        self.assertEqual(env, {})

    def test_explicit_environment_preserved_as_a_unit(self):
        hw = hardware("i915", "amdgpu", "nvidia")
        self.assertEqual(graphics.modes(hw), ("auto", "mesa", "nvidia"))
        for key in ("DRI_PRIME", "__NV_PRIME_RENDER_OFFLOAD", "__GLX_VENDOR_LIBRARY_NAME",
                    "__VK_LAYER_NV_optimus", "MESA_VK_DEVICE_SELECT", "VK_DRIVER_FILES",
                    "DXVK_FILTER_DEVICE_NAME", "__NV_PRIME_RENDER_OFFLOAD_PROVIDER"):
            with self.subTest(key=key):
                env = {key: "0"}
                graphics.apply(env, "mesa", hw)
                graphics.apply(env, "nvidia", hw)
                self.assertEqual(env, {key: "0"})
