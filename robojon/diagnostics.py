"""Relatório local de compatibilidade. Não imprime saídas brutas de utilitários."""

import os
from pathlib import Path
import re
import subprocess

from . import __version__, runtime, system


def _query(*command):
    try:
        return subprocess.run(
            command, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL, timeout=5, encoding="utf-8", errors="replace",
            env={**os.environ, "LC_ALL": "C", "MESA_SHADER_CACHE_DISABLE": "true",
                 "__GL_SHADER_DISK_CACHE": "0"},
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _opengl(output):
    # Um contexto direto também pode usar o rasterizador da CPU.
    match = re.search(r"^OpenGL renderer string: (.+)$", output, re.M)
    if not match:
        return "indisponível"
    renderer = match[1].lower()
    if re.search(r"llvmpipe|softpipe|swrast|swiftshader|software rasterizer", renderer):
        return "software"
    if re.search(r"virgl|svga3d|virtualbox", renderer):
        return "virtual"
    if "Accelerated: no" in output:
        return "software"
    if "Accelerated: yes" in output or (
        "direct rendering: Yes" in output and "OpenGL vendor string: NVIDIA Corporation" in output
    ):
        return "hardware"
    return "aceleração não confirmada"


def _vulkan(output):
    # O carregador pode listar a GPU e o dispositivo de software ao mesmo tempo.
    types = set(re.findall(r"^\s*deviceType\s*=\s*(?:VK_)?PHYSICAL_DEVICE_TYPE_(\w+)", output, re.M))
    if types & {"DISCRETE_GPU", "INTEGRATED_GPU"}:
        return "hardware disponível"
    if "VIRTUAL_GPU" in types:
        return "virtual"
    if types == {"CPU"}:
        return "software"
    return "aceleração não confirmada" if types else "indisponível"


def _version(output, attribute):
    values = re.findall(attribute + r"([0-9]{1,2})\.([0-9]{1,2})\b", output, re.M)
    if not values:
        return ""
    major, minor = max((int(a), int(b)) for a, b in values)
    return f" {major}.{minor}"


def _packages(output):
    if not output:
        yield "Pacotes de vídeo indisponíveis para consulta."
        return
    installed = set(output.splitlines())

    def status(arch, *packages):
        return "sim" if all(f"{pkg} {arch} installed" in installed for pkg in packages) else "não"

    for driver, gl, vk in (("Mesa", "libgl1-mesa-dri", "mesa-vulkan-drivers"),
                           ("NVIDIA", "libglx-nvidia0", "nvidia-vulkan-icd")):
        for arch, width in (("amd64", "64"), ("i386", "32")):
            yield (f"{driver:6} {width} bits    OpenGL {status(arch, gl)}    "
                   f"Vulkan {status(arch, vk, 'libvulkan1')}")


def _controllers(inputs=Path("/sys/class/input"), udev=Path("/run/udev/data"), nodes=Path("/dev/input")):
    # Conte as interfaces marcadas pelo udev, sem abrir os dispositivos de entrada.
    if not udev.is_dir():
        return "consulta ao udev indisponível"
    total = readable = 0
    for event in inputs.glob("event*"):
        dev = runtime._read(event / "dev")
        if not re.fullmatch(r"\d+:\d+", dev):
            continue
        attributes = runtime._read(udev / f"c{dev}").splitlines()
        if "E:ID_INPUT_JOYSTICK=1" in attributes:
            total += 1
            readable += os.access(nodes / event.name, os.R_OK)
    return f"{readable} de {total} interfaces de jogo acessíveis"


def report():
    hw = runtime.detect()
    yield f"Robojon {__version__}  /  Diagnóstico de jogos"
    yield f"CPU       {hw.cpu}  /  {hw.threads} núcleos lógicos"
    yield f"Memória   {hw.ram_gib:.1f} GiB"
    for gpu in hw.gpus:
        vram = f"  /  {gpu.vram_gib:.1f} GiB de VRAM" if gpu.vram_gib else ""
        yield f"GPU       {gpu.name}  /  {gpu.driver or 'driver não detectado'}{vram}"
    if not hw.gpus:
        yield "GPU       Não identificada pelo sistema"
    gl_info = _query("glxinfo", "-B")
    gl = _opengl(gl_info)
    version = _version(gl_info, r"^OpenGL (?:core profile )?version string: ")
    yield f"{'OpenGL' + version:12}{gl}"
    vk_info = _query("vulkaninfo", "--summary")
    vk = _vulkan(vk_info)
    # A versão da instância pode superar a suportada pelo dispositivo.
    cards = re.split(r"^\s*GPU[0-9]+:", vk_info, flags=re.M)[1:]
    matching = "\n".join(card for card in cards if _vulkan(card) == vk)
    version = _version(matching, r"^\s*apiVersion\s*=\s*")
    yield f"{'Vulkan' + version:12}{vk}"
    if gl == "software" or vk == "software":
        yield "Há renderização por software. Confira o driver de vídeo e o modo de boot."
    if gl == "indisponível" or vk == "indisponível":
        yield "Confira glxinfo -B e vulkaninfo --summary na sessão gráfica."
    if any(g.vendor == "NVIDIA" for g in hw.gpus):
        yield "Para consultar o suporte da NVIDIA, use robojon-nvidia --check."

    yield "\nPacotes Debian instalados por arquitetura"
    yield from _packages(_query("dpkg-query", "-W", "-f=${Package} ${Architecture} ${db:Status-Status}\\n"))

    yield f"\nControles   {_controllers()}"
    volume = system.volume()
    yield "Som padrão  " + ("indisponível" if volume is None else f"{volume}%")
    if not volume:
        yield "Confira a saída e o volume em Sistema → Dispositivos."
    tools = (("GameMode", "gamemoderun"), ("MangoHud", "mangohud"), ("Gamescope", "gamescope"),
             ("Wine", "wine"), ("Flatpak", "flatpak"))
    available = [label for label, tool in tools if runtime.which_tool(tool)]
    if runtime._steam_launcher():
        available.insert(0, "Steam")
    yield "Comandos    " + (", ".join(available) or "nenhum detectado")


if __name__ == "__main__":
    for line in report():
        print(line, flush=True)
