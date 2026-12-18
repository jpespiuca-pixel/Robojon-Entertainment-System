"""Hardware, biblioteca e execução de jogos sem privilégios de administrador."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import graphics

WALLPAPERS = ("blackhole", "still", "orbita")
THEMES = ("aurora", "coral", "lunar", "solar")
PROFILES = ("auto", "low", "balanced", "performance")
FPS = {"low": 30, "balanced": 60, "performance": 0}
VENDORS = {"0x1002": "AMD", "0x10de": "NVIDIA", "0x8086": "Intel"}
GPU_DRIVERS = {"amdgpu", "radeon", "i915", "xe", "nvidia", "nouveau"}
PCI_DATABASES = (Path("/usr/share/misc/pci.ids"), Path("/usr/share/hwdata/pci.ids"), Path("/usr/share/pci.ids"))
STEAM = "com.valvesoftware.Steam"


@dataclass(frozen=True)
class GPU:
    name: str
    vendor: str
    driver: str
    vram_gib: float = 0.0  # Alguns drivers não expõem esse valor no sysfs.


@dataclass(frozen=True)
class Hardware:
    cpu: str
    threads: int
    ram_gib: float
    gpus: tuple[GPU, ...]


@dataclass
class Settings:
    profile: str = "auto"
    hud: bool = False
    scaling: bool = False
    favorites: list[str] = field(default_factory=list)
    theme: str = "aurora"
    sounds: bool = False
    wallpaper: str = "blackhole"
    gpu: str = "auto"
    clean: bool = False
    wined3d: bool = False


@dataclass(frozen=True)
class Game:
    id: str
    name: str
    command: tuple[str, ...]
    kind: str = "native"
    hint: str = ""
    cwd: str | None = None
    art_slug: str = ""
    desktop_icon: str | None = None

    @property
    def available(self) -> bool:
        return bool(self.command) and not self.hint


def _read(path: Path, limit: int = 1024 * 1024) -> str:
    try:
        if not path.is_file():
            return ""
        with path.open(errors="replace") as f:
            return f.read(limit).strip()
    except OSError:
        return ""


def _gpu_model(vendor: str, device: str, db: Path) -> str:
    # O formato pci.ids agrupa os dispositivos sob o ID de cada fabricante.
    try:
        with db.open(errors="replace") as records:
            found = False
            for line in records:
                if line.startswith(("#", "\n")):
                    continue
                if not line.startswith("\t"):
                    if found:
                        break
                    found = line[:5].lower() == vendor + " "
                elif found and line[:6].lower() == "\t" + device + " ":
                    return line[5:].strip()
    except OSError:
        pass
    return device.upper()


def _nvidia_memory(path: Path) -> float:
    # Consultar apenas a placa ativa pelo endereço PCI. A ordem do nvidia-smi
    # pode diferir da do DRM e uma placa suspensa deve continuar em repouso.
    if not re.fullmatch(r"[\da-fA-F]{4}:[\da-fA-F]{2}:[\da-fA-F]{2}\.[0-7]", path.name):
        return 0.0
    if _read(path / "power/runtime_status") != "active":
        return 0.0
    binary = shutil.which("nvidia-smi")
    if not binary:
        return 0.0
    try:
        output = subprocess.check_output(
            [binary, "-i", path.name, "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, timeout=1,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return 0.0
    return int(output) / 1024 if re.fullmatch(rb"[0-9]{1,8}", output) else 0.0


def _detect_gpus(sysfs: Path, db: Path) -> tuple[GPU, ...]:
    devices = []
    # Inclui controladores 3D de notebooks híbridos, mesmo sem driver carregado.
    for path in sorted((sysfs / "bus/pci/devices").glob("*")):
        if _read(path / "class").lower().removeprefix("0x").startswith("03"):
            devices.append(path.resolve())
    for card in sorted((sysfs / "class/drm").glob("*")):
        if not re.fullmatch(r"(card|renderD)\d+", card.name):
            continue
        path = (card / "device").resolve()
        if path not in devices:
            devices.append(path)

    gpus = []
    for path in devices:
        fields = dict(line.split("=", 1) for line in _read(path / "uevent").splitlines() if "=" in line)
        vid, _, did = fields.get("PCI_ID", "").partition(":")
        vid = (_read(path / "vendor") or vid).lower().removeprefix("0x")
        did = (_read(path / "device") or did).lower().removeprefix("0x")
        if not vid:
            continue
        vendor = VENDORS.get("0x" + vid, "GPU")
        model = _gpu_model(vid, did, db)
        name = model if model.lower().startswith(vendor.lower() + " ") else f"{vendor} {model}".strip()
        try:
            driver = (path / "driver").readlink().name
        except OSError:
            driver = fields.get("DRIVER", "")
        memory = _read(path / "mem_info_vram_total")
        vram = int(memory) / 2**30 if re.fullmatch(r"[0-9]{1,20}", memory) else 0.0
        if not vram and driver == "nvidia":
            vram = _nvidia_memory(path)
        gpus.append(GPU(name, vendor, driver, vram))
    return tuple(gpus)


def _ram_gib(proc: Path, cgroup: Path) -> float:
    memory = re.search(r"^MemTotal:\s+([0-9]+)", _read(proc / "meminfo"), re.M)
    total = int(memory.group(1)) * 1024 if memory else 0
    # Em cgroups v2, MemTotal pode incluir memória inacessível à sessão.
    group = re.search(r"^0::/(.*)$", _read(proc / "self/cgroup"), re.M)
    if group and ".." not in Path(group.group(1)).parts:
        current = cgroup / group.group(1).lstrip("/")
        while True:
            limit = _read(current / "memory.max")
            if re.fullmatch(r"[0-9]{1,20}", limit):
                total = min(total, int(limit))
            if current == cgroup:
                break
            current = current.parent
    return total / 2**30


def detect() -> Hardware:
    cpu = re.search(r"^model name\s*:\s*(.+)$", _read(Path("/proc/cpuinfo")), re.M)
    try:
        threads = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        threads = os.cpu_count() or 1
    db = next((path for path in PCI_DATABASES if path.is_file()), PCI_DATABASES[0])
    return Hardware(
        cpu.group(1).strip() if cpu else platform.machine(),
        threads,
        _ram_gib(Path("/proc"), Path("/sys/fs/cgroup")),
        _detect_gpus(Path("/sys"), db),
    )


def effective_profile(settings: Settings, hw: Hardware) -> str:
    if settings.profile in FPS:
        return settings.profile
    accelerated = [gpu for gpu in hw.gpus if gpu.driver in GPU_DRIVERS]
    if hw.threads < 4 or hw.ram_gib < 6 or not accelerated:
        return "low"
    # Em um PC híbrido o jogo pode escolher a integrada, mesmo com uma GPU
    # dedicada disponível. Não presumir qual delas vai renderizar a partida.
    if hw.threads >= 8 and hw.ram_gib >= 14 and all(g.vram_gib >= 6 for g in accelerated):
        return "performance"
    return "balanced"


def _config() -> Path:
    return Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "robojon"


def _json(name: str):
    try:
        return json.loads(_read(_config() / name))
    except (ValueError, RecursionError):
        return None


def load_settings() -> Settings:
    state = _json("settings.json")
    if not isinstance(state, dict):
        return Settings()
    return Settings(
        state["profile"] if state.get("profile") in PROFILES else "auto",
        state.get("hud") is True,
        state.get("scaling") is True,
        [key for key in state["favorites"] if isinstance(key, str)]
        if isinstance(state.get("favorites"), list) else [],
        state["theme"] if state.get("theme") in THEMES else "aurora",
        state.get("sounds") is True,
        state["wallpaper"] if state.get("wallpaper") in WALLPAPERS else "blackhole",
        state["gpu"] if state.get("gpu") in ("auto", "mesa", "nvidia") else "auto",
        state.get("clean") is True,
        state.get("wined3d") is True,
    )


def save_settings(settings: Settings) -> None:
    config = _config()
    config.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=config, delete=False) as tmp:
        try:
            json.dump(asdict(settings), tmp)
            tmp.close()
            os.replace(tmp.name, config / "settings.json")
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def which_tool(name: str) -> str | None:
    return shutil.which(name) or shutil.which("/usr/games/" + name)


def _steam_launcher(flatpak: bool | None = None) -> tuple[str, ...]:
    """Sem preferência explícita, prioriza a instalação nativa."""
    if flatpak is not True:
        native = which_tool("steam")
        if native or flatpak is False:
            return (native,) if native else ()
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    roots = (Path(os.getenv("FLATPAK_USER_DIR") or data / "flatpak"),
             Path(os.getenv("FLATPAK_SYSTEM_DIR") or "/var/lib/flatpak"))
    executable = shutil.which("flatpak")
    if executable and any((root / "app" / STEAM / "current/active/metadata").is_file() for root in roots):
        return (executable, "run", STEAM)
    return ()


_VDF = re.compile(r'//[^\n]*|"([^"\\\r\n]+)"\s*"((?:[^"\\\r\n]|\\.)*)"')


def _steam_fields(path: Path):
    # VDF permite vários pares na mesma linha, comentários e aspas escapadas.
    for match in _VDF.finditer(_read(path)):
        key, value = match.groups()
        if key:
            yield key.lower(), re.sub(r'\\(["\\])', r'\1', value)


def _steam_roots(flatpak: bool) -> set[Path]:
    home = Path.home()
    if flatpak:
        home = home / ".var/app" / STEAM
    data = home / "data" if flatpak else Path(os.getenv("XDG_DATA_HOME") or home / ".local/share")
    roots = set()
    for path in (home / ".steam/steam", home / ".steam/root", home / ".steam/debian-installation",
                 home / ".local/share/Steam", data / "Steam"):
        try:
            roots.add(path.resolve(strict=True))
        except (OSError, RuntimeError):
            # Uma unidade desconectada ou um link circular não invalida as demais.
            continue
    return roots


def _steam_libraries(flatpak: bool) -> set[Path]:
    roots = _steam_roots(flatpak)
    folders = set(roots)
    for root in roots:
        for index in ("steamapps/libraryfolders.vdf", "SteamApps/libraryfolders.vdf",
                      "config/libraryfolders.vdf"):
            for key, value in _steam_fields(root / index):
                # Clientes antigos associam índices numéricos diretamente à pasta.
                if (key == "path" or key.isdecimal()) and value.startswith("/") and "\0" not in value:
                    folders.add(Path(value))
    return {folder / name for folder in folders for name in ("steamapps", "SteamApps")}


def _wide_image(path: Path) -> bool:
    """Reconhece capas horizontais pelo cabeçalho, sem decodificar cada imagem."""
    try:
        with path.open("rb") as image:
            data = image.read(65536)
    except OSError:
        return False
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        width, height = struct.unpack_from(">II", data, 16)
        return width > height > 0
    if data.startswith(b"\xff\xd8"):
        offset = 2
        while offset + 9 <= len(data) and data[offset] == 0xff:
            marker = data[offset + 1]
            if marker in (0xc0, 0xc1, 0xc2):
                height, width = struct.unpack_from(">HH", data, offset + 5)
                return width > height > 0
            offset += 2 + int.from_bytes(data[offset + 2:offset + 4], "big")
    return False


def custom_covers(game: Game):
    if re.fullmatch(r"(?:steam|local)-[a-z0-9_-]+|lutris-(?:flatpak-)?[0-9]+|"
                    r"heroic-(?:gog|legendary)-[A-Za-z0-9][A-Za-z0-9._-]{0,127}", game.id):
        for suffix in (".png", ".jpg", ".jpeg"):
            path = _config() / "covers" / (game.id + suffix)
            if path.is_file():
                yield path


def steam_cover(game: Game) -> Path | None:
    """Busca capas locais antigas e as imagens com nomes em hash do Steam atual."""
    match = re.fullmatch(r"steam-([0-9]{1,10})", game.id)
    if not match:
        return None
    appid = match[1]
    for root in sorted(_steam_roots(STEAM in game.command)):
        cache = root / "appcache/librarycache"
        folder = cache / appid
        for name in ("header.jpg", "library_hero.jpg", "capsule_616x353.jpg"):
            for path in (folder / name, cache / f"{appid}_{name}"):
                if path.is_file():
                    return path
        for path in sorted(folder.glob("*")):
            if (path.suffix.lower() in (".jpg", ".jpeg", ".png")
                    and "logo" not in path.stem and path.is_file() and _wide_image(path)):
                return path
    return None


def _steam_titles(flatpak: bool) -> dict[str, str]:
    """Lê só metadados locais. O único argumento derivado é um AppID decimal."""
    titles = {}
    for library in sorted(_steam_libraries(flatpak)):
        try:
            manifests = sorted(library.glob("appmanifest_*.acf"))
        except OSError:
            continue
        for path in manifests:
            fields = dict(_steam_fields(path))
            appid = fields.get("appid", "")
            name = fields.get("name", "").strip()
            flags = fields.get("stateflags", "4")
            if not (re.fullmatch("[0-9]{1,10}", appid) and path.stem == "appmanifest_" + appid
                    and re.fullmatch("[0-9]{1,10}", flags) and int(flags) & 4
                    and name and name.isprintable()):
                continue
            if name.startswith(("Proton ", "Steam Linux Runtime", "Steamworks Common")):
                continue
            titles[appid] = name
    return titles


def _custom_games() -> list[Game]:
    rows = _json("games.json")
    if not isinstance(rows, list):
        return []
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        game_id, name, args, cwd = (row.get(k) for k in ("id", "name", "command", "cwd"))
        if not (isinstance(game_id, str) and re.fullmatch("[a-z0-9_-]+", game_id)
                and isinstance(name, str) and name.strip() and name.isprintable()
                and isinstance(args, list) and args
                and all(isinstance(a, str) and "\0" not in a for a in args) and args[0]
                and (cwd is None or isinstance(cwd, str) and "\0" not in cwd)):
            continue
        if cwd is not None:
            cwd = os.path.expanduser(cwd)
            if not os.path.isabs(cwd):
                continue
        program = os.path.expanduser(args[0])
        if os.path.dirname(program) and not os.path.isabs(program):
            if not cwd:
                continue
            program = os.path.join(cwd, program)
        hint = ""
        if cwd and not os.path.isdir(cwd):
            hint = "Pasta do jogo indisponível."
        elif not shutil.which(program):
            hint = "Executável do jogo indisponível."
        result[game_id] = Game("local-" + game_id, name, (program, *args[1:]), hint=hint, cwd=cwd)
    return list(result.values())


def _steam_games() -> list[Game]:
    launchers = [cmd for flatpak in (False, True) if (cmd := _steam_launcher(flatpak))]
    steam = launchers[0] if launchers else ()
    hint = "" if steam else "Instale o Steam para continuar."
    library = [Game("steam", "Steam", (*steam, "-gamepadui") if steam else (), "steam", hint)]
    titles = {}
    for launcher in launchers:
        for appid, name in _steam_titles(flatpak=STEAM in launcher).items():
            # O comando também identifica o cache de capas usado em steam_cover.
            command = (*launcher, "steam://rungameid/" + appid)
            titles.setdefault(appid, Game("steam-" + appid, name, command, "steam"))
    return library + sorted(titles.values(), key=lambda game: game.name.casefold())


def games() -> list[Game]:
    from . import stores
    return _steam_games() + _custom_games() + stores.games()


def _prepare(game: Game, settings: Settings, hw: Hardware) -> tuple[list[str], dict[str, str]]:
    if not game.available:
        raise ValueError(game.hint or "Jogo sem comando de execução.")
    env = os.environ.copy()
    command = list(game.command)
    # Steam pode encaminhar o URI a um processo que já está rodando. O perfil
    # deve ser aplicado dentro do comando de inicialização do título.
    if game.kind in ("steam", "store", "desktop") or Path(command[0]).name == "flatpak":
        return command, env
    graphics.apply(env, settings.gpu, hw)
    if settings.wined3d and game.id == "cli":
        env.setdefault("PROTON_USE_WINED3D", "1")
    if settings.clean:
        return command, env

    profile = effective_profile(settings, hw)
    fps = FPS[profile]
    gamescope = which_tool("gamescope") if settings.scaling and game.kind == "native" else None
    gamemode = which_tool("gamemoderun")
    hud = which_tool("mangohud")
    if hud and (settings.hud or (fps and not gamescope)):
        config = ["fps", "frametime", "cpu_stats", "gpu_stats", "ram", "vram"] if settings.hud else ["no_display"]
        if fps and not gamescope:
            config.append(f"fps_limit={fps}")
        env["MANGOHUD_CONFIG"] = ",".join(config)
        command = [hud, *command]
    if gamescope:
        width, height = {"low": (1280, 720), "balanced": (1600, 900), "performance": (1920, 1080)}[profile]
        limit = ["-r", str(fps)] if fps else []
        command = [gamescope, "-f", "-w", str(width), "-h", str(height), "-F", "fsr", *limit, "--", *command]
    if gamemode:
        command = [gamemode, *command]
    return command, env


def launch(game: Game, settings: Settings, hw: Hardware) -> subprocess.Popen:
    command, env = _prepare(game, settings, hw)
    return subprocess.Popen(command, env=env, cwd=game.cwd)


def main(argv: list[str]) -> int:
    hw, settings = detect(), load_settings()
    if not argv:
        print(json.dumps({"hardware": asdict(hw), "settings": asdict(settings),
                          "profile": effective_profile(settings, hw),
                          "tools": {name: which_tool(name) for name in ("gamescope", "gamemoderun", "mangohud")},
                          "games": {g.id: g.hint or g.name for g in games()}}, indent=2, ensure_ascii=False))
        return 0
    if argv[0] != "run" or len(argv) < 2:
        print("Uso: python3 -m robojon.runtime [run executável argumentos...]", file=sys.stderr)
        return 2
    command, env = _prepare(Game("cli", "CLI", tuple(argv[1:])), settings, hw)
    try:
        os.execvpe(command[0], command, env)
    except OSError as error:
        print(error, file=sys.stderr)
        return 127 if isinstance(error, FileNotFoundError) else 126


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
