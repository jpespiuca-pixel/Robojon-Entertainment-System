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


def frame_matches(ppm, game):
    """Reconhece o botão e, no menu, o destaque da aba Jogos na sessão live."""
    with ppm.open("rb") as stream:
        if stream.readline().strip() != b"P6":
            raise RuntimeError("Captura PPM inválida")
        width, height = map(int, stream.readline().split())
        stream.readline()
        pixels = stream.read()
    scale = min(width / 1440, height / 810)
    x0, y0 = (width-1440*scale)/2, (height-810*scale)/2
    region = (90, 540, 520, 600) if game else (110, 413, 226, 456)
    hits = 0
    for y in range(region[1], region[3], 4):
        for x in range(region[0], region[2], 4):
            offset = 3 * (int(y0+y*scale)*width + int(x0+x*scale))
            r, g, b = pixels[offset:offset+3]
            if g > 220 and b > 225 and (r < 130 if game else r > 230):
                hits += 1
    if game:
        return hits > 800
    if hits <= 160:
        return False
    # O botão branco sozinho também pode aparecer em uma janela do Xfce.
    cyan = 0
    for y in range(86, 90):
        for x in range(360, 420, 3):
            offset = 3 * (int(y0+y*scale)*width + int(x0+x*scale))
            r, g, b = pixels[offset:offset+3]
            if r < 165 and g > 185 and b > 190:
                cyan += 1
    return cyan >= 20


def check_frame(monitor, tmp, capture, game):
    ppm = tmp / "frame.ppm"
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        screenshot(monitor, ppm)
        if frame_matches(ppm, game):
            screenshot(monitor, capture)
            return
        time.sleep(1)
    screenshot(monitor, capture)
    raise SystemExit(f"Tela inesperada. Confira {capture}.")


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
            probe = time.monotonic() + 30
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
                        probe = time.monotonic() + 10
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
                key(monitor, "ctrl", "alt", "t")
                time.sleep(25)
                screenshot(monitor, out / "uefi-terminal.png")
                print("Confira visualmente a captura do terminal.")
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
    parser.add_argument("--play", action="store_true", help="Abrir Órbita e voltar ao menu")
    parser.add_argument("--installer", action="store_true", help="Capturar a abertura do instalador")
    parser.add_argument("--uefi", action="store_true")
    parser.add_argument("--timeout", type=int, default=360, help="limite em segundos")
    args = parser.parse_args()
    if not args.iso.is_file() or args.timeout < 1:
        parser.error("Informe uma ISO existente e um tempo limite positivo.")
    with tempfile.TemporaryDirectory() as tmp:
        boot(args.iso.resolve(), args.out.resolve(), args.uefi, args.timeout, Path(tmp), args.play, args.installer)


if __name__ == "__main__":
    main()
