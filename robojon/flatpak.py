"""Gerencie clientes de jogos do Flathub na sua conta do Robojon."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

from . import runtime, system
from .stores import CLIENTS

FLATPAK = "/usr/bin/flatpak"
SOURCE = "https://flathub.org/repo/flathub.flatpakrepo"
REPOS = {"https://dl.flathub.org/repo", "https://flathub.org/repo"}


def _locations():
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    return (Path(os.getenv("FLATPAK_USER_DIR") or data / "flatpak"),
            Path(os.getenv("FLATPAK_SYSTEM_DIR") or "/var/lib/flatpak"))


def _installed(root, package):
    return (root / "app" / package / "current/active/metadata").is_file()


def status():
    """Mostra apenas os perfis que o menu procura, sem consultar a rede."""
    user, shared = _locations()
    for number, (key, (name, package)) in enumerate(CLIENTS.items(), 1):
        formats = []
        if runtime.which_tool(key):
            formats.append("nativo")
        if _installed(user, package):
            formats.append("Flatpak pessoal")
        if _installed(shared, package):
            formats.append("Flatpak do sistema")
        print(f"{number}. {name} — {', '.join(formats) or 'ausente'}")
    print("Para exibir os jogos instalados, escolha Sistema → Atualizar biblioteca.")


def _flathub():
    # O nome do remoto sozinho não identifica a origem dos aplicativos.
    result = subprocess.run(
        [FLATPAK, "remotes", "--user", "--show-disabled", "--columns=name,url,options"],
        capture_output=True, text=True, check=True, timeout=10, env={**os.environ, "LC_ALL": "C"},
    )
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if fields[0] != "flathub":
            continue
        if (len(fields) < 2 or fields[1].rstrip("/") not in REPOS
                or "no-gpg-verify" in line or "disabled" in line):
            raise ValueError("O remoto pessoal flathub exige revisão. Confira flatpak remotes --user --show-disabled -d.")
        return True
    return False


def install(key):
    if os.geteuid() == 0:
        raise ValueError("Use a sua conta pessoal, sem sudo.")
    if system._live():
        raise ValueError("Instale o Robojon no disco antes de adicionar clientes.")
    if not os.access(FLATPAK, os.X_OK):
        raise ValueError("O pacote flatpak está ausente.")
    name, package = CLIENTS[key]
    if _installed(_locations()[0], package):
        print(f"{name} já está instalado na sua conta. Para atualizar, use flatpak update --user {package}.")
        return

    configured = _flathub()
    if not configured:
        print(f"Será adicionado o repositório pessoal flathub a partir de {SOURCE}.")
    print(f"O Flatpak vai baixar {name} ({package}) e dependências do Flathub para a sua conta.")
    if input("Digite SIM para continuar ou pressione Enter para cancelar. ").strip() != "SIM":
        print("Operação cancelada.")
        return
    if not configured:
        subprocess.run([FLATPAK, "remote-add", "--user", "--from", "flathub", SOURCE], check=True)
    if not _flathub():
        raise ValueError("Não foi possível verificar o remoto flathub.")
    # O Flatpak exibe as permissões e pede sua própria confirmação.
    subprocess.run([FLATPAK, "install", "--user", "flathub", package], check=True)
    print("Volte ao menu e escolha Sistema → Atualizar biblioteca.")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="robojon-lojas", description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true", help="consultar apenas instalações locais")
    action.add_argument("--install", choices=CLIENTS, help="adicionar o Flatpak de um cliente")
    args = parser.parse_args(argv)
    try:
        status()
        if args.check:
            return 0
        key = args.install
        if key is None:
            if system._live():
                print("Instale o Robojon no disco para adicionar clientes.")
                return 0
            choice = input("Qual Flatpak deseja instalar? Digite o número ou Enter para sair. ").strip()
            if not choice:
                return 0
            numbers = {str(i): key for i, key in enumerate(CLIENTS, 1)}
            if choice not in numbers:
                raise ValueError("Escolha um número da lista.")
            key = numbers[choice]
        install(key)
    except (KeyboardInterrupt, EOFError):
        print("\nOperação interrompida.")
        return 130
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Não foi possível concluir a operação. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
