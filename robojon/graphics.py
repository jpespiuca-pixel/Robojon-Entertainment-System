"""Seleção opcional de GPU por processo em computadores híbridos."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .runtime import Hardware

_MESA = {"amdgpu", "radeon", "i915", "xe", "nouveau"}
_OFFLOAD = {
    "mesa": {"DRI_PRIME": "1"},
    "nvidia": {
        "__NV_PRIME_RENDER_OFFLOAD": "1",
        "__GLX_VENDOR_LIBRARY_NAME": "nvidia",
        "__VK_LAYER_NV_optimus": "NVIDIA_only",
    },
}
# Não combinar seletores potencialmente conflitantes de GLX, Vulkan e Proton.
_OVERRIDES = {
    "MESA_VK_DEVICE_SELECT", "MESA_LOADER_DRIVER_OVERRIDE", "LIBGL_ALWAYS_SOFTWARE",
    "VK_ICD_FILENAMES", "VK_DRIVER_FILES", "__NV_PRIME_RENDER_OFFLOAD_PROVIDER",
    "DXVK_FILTER_DEVICE_NAME", "VKD3D_FILTER_DEVICE_NAME",
}.union(*_OFFLOAD.values())


def modes(hw: Hardware) -> tuple[str, ...]:
    """O driver em uso importa mais que a ordem ou o fabricante das placas."""
    drivers = [gpu.driver for gpu in hw.gpus]
    mesa = sum(driver in _MESA for driver in drivers)
    result = ["auto"]
    if mesa >= 2:
        result.append("mesa")
    if mesa and "nvidia" in drivers:
        result.append("nvidia")
    return tuple(result)


def apply(env: dict[str, str], mode: str, hw: Hardware) -> None:
    """Aplica PRIME ao ambiente do jogo, respeitando a seleção do usuário."""
    if mode == "auto" or mode not in modes(hw) or not _OVERRIDES.isdisjoint(env):
        return
    env.update(_OFFLOAD[mode])
