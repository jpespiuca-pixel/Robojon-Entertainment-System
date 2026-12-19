#!/usr/bin/env python3
"""Inicializa a ISO sem disco de instalação e captura a tela do primeiro login."""

import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time

READY = b"ROBOJON_HUD_READY"


def qmp(monitor, request):
    """Espera a confirmação do QMP, ignorando notificações assíncronas."""
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(15)
        sock.connect(str(monitor))
        with sock.makefile("rb") as stream:
            if "QMP" not in json.loads(stream.readline()):
                raise RuntimeError("Saudação QMP inválida")
            for command in [{"execute": "qmp_capabilities"}, request]:
                sock.sendall(json.dumps(command).encode() + b"\n")
                while True:
                    reply = json.loads(stream.readline())
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    if "return" in reply:
                        break


def screenshot(monitor, destination):
    qmp(monitor, {"execute": "screendump", "arguments": {
        "filename": str(destination), "format": destination.suffix[1:],
    }})


def key(monitor, *codes):
    qmp(monitor, {"execute": "send-key", "arguments": {
        "keys": [{"type": "qcode", "data": code} for code in codes]
    }})


def frame_matches(ppm, game=False, *, tab="games"):
    """Confere os elementos da sessão live, descontando as barras da tela."""
    with ppm.open("rb") as stream:
        if stream.readline().strip() != b"P6":
            raise RuntimeError("Captura PPM inválida")
        width, height = map(int, stream.readline().split())
        if stream.readline().strip() != b"255":
            raise RuntimeError("Captura PPM fora do formato RGB de 8 bits")
        pixels = stream.read()
    if len(pixels) != width * height * 3:
        raise RuntimeError("Captura PPM incompleta")
    scale = min(width / 1440, height / 810)
    x0, y0 = (width-1440*scale)/2, (height-810*scale)/2

    def hits(xs, ys, color):
        count = 0
        for y in ys:
            for x in xs:
                offset = 3 * (int(y0+y*scale)*width + int(x0+x*scale))
                if color(*pixels[offset:offset+3]):
                    count += 1
        return count

    def cyan(r, g, b):
        return r < 165 and g > 185 and b > 190

    def white(r, g, b):
        return r > 230 and g > 220 and b > 225

    if game:
        title = hits(range(82, 510, 4), range(132, 210, 4), white)
        button = hits(range(90, 520, 4), range(540, 600, 4),
                      lambda r, g, b: r < 130 and g > 220 and b > 225)
        return title > 240 and button > 800

    # Uma janela clara ou o fundo do Xfce podem coincidir com uma região.
    # Exija um único sublinhado ativo e o controle característico da tela.
    active = {name for name, x in (("games", 360), ("system", 490), ("desktop", 660))
              if hits(range(x, x + 60, 3), range(86, 90), cyan) >= 20}
    if tab == "minimized":
        # O terminal da ISO tem fundo preto sobre o papel de parede.
        # Não aceitar uma tela vazia na troca de janela do SDL.
        xs, ys = range(0, 1440, 16), range(0, 810, 16)
        return (not active and hits(xs, ys, lambda r, g, b: max(r, g, b) < 8) > 200
                and hits(xs, ys, lambda r, g, b: max(r, g, b) - min(r, g, b) > 40) > 25)
    if tab == "documents":
        # Documentos mantém Apps sublinhado, com Abrir arquivo em destaque.
        return active == {"desktop"} and hits(range(95, 620, 8), range(275, 320, 4), cyan) > 500
    if active != {tab}:
        return False
    if tab == "system":
        return hits(range(350, 580, 6), range(236, 274, 4),
                    lambda r, g, b: g > 180 and b > 190) >= 180
    if tab == "desktop":
        return hits(range(79, 84), range(270, 360, 3), cyan) >= 24
    return hits(range(110, 226, 4), range(413, 456, 4), white) > 160


def check_frame(monitor, tmp, capture, game=False, *, tab="games"):
    ppm = tmp / "frame.ppm"
    deadline = time.monotonic() + 90
    previous = False
    while time.monotonic() < deadline:
        screenshot(monitor, ppm)
        matches = frame_matches(ppm, game, tab=tab)
        if matches and previous:
            screenshot(monitor, capture)
            return
        previous = matches
        time.sleep(1)
    screenshot(monitor, capture)
    raise SystemExit(f"Tela inesperada. Confira {capture}.")


def check_desktop(monitor, tmp, out):
    key(monitor, "tab")
    check_frame(monitor, tmp, out / "uefi-sistema.png", tab="system")
    key(monitor, "d")
    check_frame(monitor, tmp, out / "uefi-desktop.png", tab="desktop")
    key(monitor, "o")
    check_frame(monitor, tmp, out / "uefi-documentos.png", tab="documents")
    key(monitor, "esc")
    check_frame(monitor, tmp, out / "uefi-apps-volta.png", tab="desktop")
    key(monitor, "ctrl", "alt", "t")
    # O Xfce pode levar alguns segundos para desenhar a janela no TCG.
    # A saída do painel é automática. O conteúdo do terminal requer revisão.
    time.sleep(25)
    check_frame(monitor, tmp, out / "uefi-terminal.png", tab="minimized")
    key(monitor, "meta_l", "spc")
    check_frame(monitor, tmp, out / "uefi-reabrir.png")
    print("Sistema, Apps e Documentos abriram, o menu voltou após Super+Espaço. Confira a captura do terminal.")


def boot(iso, out, uefi, timeout, tmp, play, installer):
    out.mkdir(parents=True, exist_ok=True)
    mode = "uefi" if uefi else "bios"
    serial = out / f"{mode}.log"
    capture = out / f"{mode}.png"
    serial.write_bytes(b"")
    capture.unlink(missing_ok=True)
    monitor = tmp / "monitor.sock"
    cmd = [
        "qemu-system-x86_64", "-machine", "q35", "-accel", "tcg", "-cpu", "max",
        "-smp", "2", "-m", "4096", "-display", "none", "-vga", "none",
        "-device", "virtio-vga,xres=1280,yres=720", "-nic", "none",
        "-no-reboot", "-boot", "d", "-monitor", "none",
        "-serial", f"file:{serial}", "-qmp", f"unix:{monitor},server=on,wait=off",
        "-drive", f"file={str(iso).replace(',', ',,')},format=raw,media=cdrom,readonly=on",
    ]
    if uefi:
        nvram = shutil.copy("/usr/share/OVMF/OVMF_VARS_4M.fd", tmp)
        cmd += [
            "-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
            "-drive", f"if=pflash,format=raw,file={nvram}",
        ]
    print(f"Iniciando {iso} ({mode.upper()}). Log serial em {serial}", flush=True)
    with subprocess.Popen(cmd) as vm:
        try:
            deadline = time.monotonic() + timeout
            probe = time.monotonic() + min(30, timeout / 2)
            with serial.open("rb") as log:
                tail = b""
                while time.monotonic() < deadline:
                    if vm.poll() is not None:
                        raise SystemExit(f"QEMU encerrou antes do HUD (status {vm.returncode}).")
                    tail = tail[-len(READY):] + log.read()
                    if READY in tail:
                        time.sleep(4)
                        break
                    # Algumas sessões live chegam ao painel sem disparar a
                    # unidade .path do systemd. Exigir a mesma tela nos dois casos.
                    if time.monotonic() >= probe:
                        frame = tmp / "boot.ppm"
                        screenshot(monitor, frame)
                        if frame_matches(frame, False):
                            print("Menu detectado pela tela antes do sinal serial.")
                            break
                        probe = time.monotonic() + 5
                    time.sleep(0.5)
                else:
                    screenshot(monitor, capture)
                    raise SystemExit(f"HUD não confirmado em {timeout}s. Veja {serial} e {capture}.")
            check_frame(monitor, tmp, capture, False)
            if play:
                key(monitor, "ret")
                check_frame(monitor, tmp, out / f"{mode}-orbita.png", True)
                key(monitor, "esc")
                check_frame(monitor, tmp, out / f"{mode}-volta.png", False)
                print("Órbita abriu e o menu voltou.")
            if uefi and play:
                check_desktop(monitor, tmp, out)
            if installer:
                # Somente o leitor de CD virtual está ligado. Capturar a tela
                # de boas-vindas sem interagir com o particionador.
                for code in ("tab", "up", "ret", "ret"):
                    key(monitor, code)
                    time.sleep(2)
                screenshot(monitor, out / f"{mode}-confirmacao.png")
                key(monitor, "ret")
                for delay in (15, 30, 45, 60):
                    time.sleep(15)
                    screenshot(monitor, out / f"{mode}-instalador-{delay}.png")
                print("Confira visualmente as capturas do instalador.")
            print(f"HUD pronto. Captura em {capture}")
        finally:
            vm.terminate()
            try:
                vm.wait(timeout=5)
            except subprocess.TimeoutExpired:
                vm.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--play", action="store_true",
                        help="Abrir Órbita e voltar ao menu. No UEFI, testar também Sistema, Apps, Terminal e Super+Espaço.")
    parser.add_argument("--installer", action="store_true", help="Capturar a abertura do instalador")
    parser.add_argument("--uefi", action="store_true")
    parser.add_argument("--timeout", type=int, default=360, help="limite em segundos")
    args = parser.parse_args()
    if args.uefi and args.play and args.installer:
        parser.error("No UEFI, execute --installer separadamente de --play.")
    if not args.iso.is_file() or args.timeout < 1:
        parser.error("Informe uma ISO existente e um tempo limite positivo.")
    with tempfile.TemporaryDirectory() as tmp:
        boot(args.iso.resolve(), args.out.resolve(), args.uefi, args.timeout, Path(tmp), args.play, args.installer)


if __name__ == "__main__":
    main()
