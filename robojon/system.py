"""Controles da sessão local do Robojon."""

import os
from pathlib import Path
import re
import shutil
import subprocess

_SUPPLIES = Path("/sys/class/power_supply")
_SINK = "@DEFAULT_AUDIO_SINK@"
_TOOLS = {
    "terminal": ("xfce4-terminal",),
    "diagnostics": ("xfce4-terminal", "--hold", "--execute", "/usr/local/bin/robojon-check"),
    "stores": ("xfce4-terminal", "--hold", "--execute", "/usr/local/bin/robojon-lojas"),
    "wine_install": ("xfce4-terminal", "--hold", "--execute", "/usr/local/bin/robojon-wine", "--install"),
    "wine_add": ("xfce4-terminal", "--hold", "--execute", "/usr/local/bin/robojon-wine", "--pick"),
    "joystick": ("jstest-gtk",),
    "wifi": ("xfce4-terminal", "--execute", "nmtui", "connect"),
    "network": ("nm-connection-editor",),
    "bluetooth": ("blueman-manager",),
    "audio": ("pavucontrol",),
    "display": ("xfce4-display-settings",),
    "update": (
        "xfce4-terminal", "--hold", "--execute", "/bin/sh", "-c",
        "sudo /usr/bin/apt -o APT::Update::Error-Mode=any update && sudo /usr/bin/apt upgrade",
    ),
}
_POWER = {"shutdown": "poweroff", "reboot": "reboot", "suspend": "suspend"}


def _query(*command: str) -> str | None:
    try:
        result = subprocess.run(
            command, capture_output=True, check=True, timeout=1,
            encoding="utf-8", errors="replace", env={**os.environ, "LC_ALL": "C.UTF-8"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip()


def volume() -> int | None:
    """Volume audível da saída padrão. O silêncio aparece como zero."""
    output = _query("wpctl", "get-volume", _SINK)
    match = re.fullmatch(r"Volume: (\d{1,3}(?:\.\d+)?)( \[MUTED\])?", output or "")
    if not match:
        return None
    return 0 if match[2] else round(float(match[1]) * 100)


def change_volume(delta: int) -> int | None:
    current = volume()
    if current is None or not delta:
        return current
    target = max(0, min(100, current + delta))
    if target == current:
        return current
    if _query("wpctl", "set-volume", _SINK, f"{target}%") is None:
        return None
    # Em silêncio, aumentar começa no primeiro passo, sem restaurar o volume antigo.
    if current == 0 and target > 0 and _query("wpctl", "set-mute", _SINK, "0") is None:
        return None
    return target


def battery() -> int | None:
    """Primeira bateria interna. Ignora periféricos Bluetooth e USB."""
    for device in sorted(_SUPPLIES.glob("*")):
        try:
            if (device / "type").read_text().strip() != "Battery":
                continue
            scope = device / "scope"
            if scope.exists() and scope.read_text().strip() == "Device":
                continue
            charge = int((device / "capacity").read_text())
            if 0 <= charge <= 100:
                return charge
        except (ValueError, OSError):
            continue
    return None


def storage() -> str:
    try:
        free = shutil.disk_usage(Path.home()).free
    except (OSError, RuntimeError):
        return "Indisponível"
    return f"{free / 2**30:.1f} GiB livres".replace(".", ",")


def network() -> str:
    output = _query("nmcli", "-t", "-e", "no", "-f", "TYPE,NAME", "connection", "show", "--active")
    if output is None:
        return "Indisponível"
    for line in output.splitlines():
        kind, _, name = line.partition(":")
        if name and kind != "loopback":
            return "".join(c for c in name if c.isprintable())[:80]
    return "Desconectado"


def _live() -> bool:
    return (Path("/run/live/medium").is_dir()
            or "boot=live" in Path("/proc/cmdline").read_text().split())


def tool(key: str) -> subprocess.Popen:
    if key not in _TOOLS:
        raise ValueError("Ferramenta desconhecida.")
    if key == "update" and _live():
        raise ValueError("Para atualizar, inicie o sistema instalado no disco.")
    return subprocess.Popen(_TOOLS[key])


def power(key: str) -> subprocess.Popen:
    if key not in _POWER:
        raise ValueError("Ação de energia desconhecida.")
    return subprocess.Popen(("systemctl", "--no-block", _POWER[key]))
