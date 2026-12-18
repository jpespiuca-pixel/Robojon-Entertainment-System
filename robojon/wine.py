"""Assistente opcional do Wine para a biblioteca do Robojon."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .runtime import _config

WINE = Path("/usr/bin/wine")
HELPER = "/usr/local/bin/robojon-wine"
PACKAGES = ("wine", "wine64", "wine32:i386", "fonts-wine", "libvulkan1", "libvulkan1:i386",
            "libgl1", "libgl1:i386")
MAX_LIBRARY = 1024 * 1024  # Mesmo limite de leitura do menu.


def _confirm(prompt):
    if input(f"{prompt} Digite SIM para continuar. ").strip() != "SIM":
        raise ValueError("Operação cancelada.")


def _query(*args):
    return subprocess.check_output(args, text=True).strip()


def install():
    if Path("/run/live/medium").exists() or "boot=live" in Path("/proc/cmdline").read_text().split():
        raise ValueError("Instale o Robojon no disco e reinicie fora da sessão live.")
    if _query("/usr/bin/findmnt", "-n", "-o", "FSTYPE", "/") in ("", "overlay", "squashfs", "aufs", "tmpfs"):
        raise ValueError("A instalação requer o Robojon no disco.")
    if (not Path("/etc/debian_version").read_text().startswith("13.")
            or _query("/usr/bin/dpkg", "--print-architecture") != "amd64"):
        raise ValueError("O assistente requer Debian 13 amd64.")
    if "i386" not in _query("/usr/bin/dpkg", "--print-foreign-architectures").splitlines():
        raise ValueError("O dpkg precisa da arquitetura i386 para o Wine de 32 bits.")

    _confirm("Atualizar os índices dos repositórios APT?")
    sudo = ["/usr/bin/sudo", "/usr/bin/apt-get"]
    subprocess.run([*sudo, "-o", "APT::Update::Error-Mode=any", "update"], check=True)
    plan = ["--no-remove", "install", *PACKAGES]
    subprocess.run(["/usr/bin/apt-get", "--simulate", *plan], check=True)
    _confirm("Instalar o Wine e as bibliotecas da simulação acima?")
    subprocess.run([*sudo, *plan], check=True)


def _library(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("games.json precisa ser um arquivo comum.")
    if not path.exists():
        return []
    with path.open("rb") as stream:
        data = stream.read(MAX_LIBRARY + 1)
    if len(data) > MAX_LIBRARY:
        raise ValueError("A biblioteca excede o limite de 1 MiB.")
    games = json.loads(data.decode("utf-8"))
    if not isinstance(games, list) or not all(isinstance(game, dict) for game in games):
        raise ValueError("Verifique games.json. O arquivo deve conter uma lista de jogos.")
    return games


def _id(exe):
    return "wine-" + hashlib.sha256(os.fsencode(exe)).hexdigest()[:20]


def register(exe, name):
    name = (exe.stem if name is None else name).strip()
    if not name or not name.isprintable():
        raise ValueError("Informe um nome de jogo válido.")
    entry = {"id": _id(exe), "name": name, "cwd": str(exe.parent),
             "command": [HELPER, "--run", str(exe)]}
    directory = _config()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "games.json"
    # Serializar dois cadastros simultâneos e publicar o JSON em uma única operação.
    lock = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        games = _library(path)
        if any(game.get("id") == entry["id"] for game in games):
            raise ValueError("Jogo já registrado. A biblioteca foi mantida.")
        games.append(entry)
        data = (json.dumps(games, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        if len(data) > MAX_LIBRARY:
            raise ValueError("A biblioteca ultrapassaria o limite de 1 MiB.")
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
            try:
                tmp.write(data)
                tmp.close()
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
    finally:
        os.close(lock)
    print(f"{name} adicionado. No menu, use Sistema → Atualizar biblioteca.")


def run(exe):
    home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not home.is_absolute():
        raise ValueError("XDG_DATA_HOME precisa ser um caminho absoluto.")
    prefix = home / "robojon/wine" / _id(exe)
    prefix.mkdir(parents=True, mode=0o700, exist_ok=True)
    if prefix.is_symlink():
        raise ValueError("O prefixo do Wine precisa ser uma pasta própria.")
    env = dict(os.environ, WINEPREFIX=str(prefix))
    env.pop("WINEARCH", None)  # O Wine seleciona a arquitetura do prefixo.
    os.chdir(exe.parent)
    os.execve(WINE, [str(WINE), str(exe)], env)


def pick():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    window = Gtk.FileChooserDialog(title="Adicionar jogo de Windows", action=Gtk.FileChooserAction.OPEN)
    window.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Adicionar", Gtk.ResponseType.OK)
    extensions = Gtk.FileFilter()
    extensions.set_name("Executáveis de Windows")
    extensions.add_pattern("*.[eE][xX][eE]")
    window.add_filter(extensions)
    window.set_local_only(True)
    try:
        if window.run() == Gtk.ResponseType.OK:
            return Path(window.get_filename())
    finally:
        window.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="verificar o Wine")
    actions.add_argument("--install", action="store_true", help="instalar Wine com suporte a 32 e 64 bits")
    actions.add_argument("--pick", action="store_true", help="escolher um arquivo .exe na área de trabalho")
    actions.add_argument("--add", type=Path, metavar="JOGO.EXE", help="cadastrar um jogo local confiável")
    actions.add_argument("--run", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--name", metavar="NOME", help="nome a exibir na biblioteca com --add")
    args = parser.parse_args(argv)
    if args.name is not None and not args.add:
        parser.error("--name requer --add")
    try:
        if args.pick:
            args.add = pick()
            if not args.add:
                return 0
        if not (args.install or args.add or args.run):
            print("Wine disponível." if os.access(WINE, os.X_OK) else "Wine ausente. Use robojon-wine --install.")
            return 0
        if os.geteuid() == 0:
            raise ValueError("Execute como usuário comum. O assistente solicita sudo apenas para o APT.")
        if args.install:
            install()
        else:
            if not os.access(WINE, os.X_OK):
                raise ValueError("Instale o Wine antes com robojon-wine --install.")
            exe = (args.add or args.run).expanduser().resolve(strict=True)
            if exe.suffix.lower() != ".exe" or not exe.is_file() or not os.access(exe, os.R_OK):
                raise ValueError("Escolha um arquivo .exe legível.")
            if args.add:
                register(exe, args.name)
            else:
                run(exe)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, EOFError) as error:
        print(f"Não foi possível concluir a operação. {error}", file=sys.stderr)
        return 1
    return 0
