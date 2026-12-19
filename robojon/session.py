"""Um menu por sessão gráfica. A barra só envia a aba que o usuário escolheu."""

from contextlib import contextmanager
import os
from pathlib import Path
import socket

TABS = {"games": 0, "system": 4, "desktop": 6, "documents": 8}


@contextmanager
def channel(request, windowed=False):
    runtime = os.getenv("XDG_RUNTIME_DIR")
    if windowed or not runtime:
        yield None
        return
    root = Path(runtime)
    try:
        info = root.stat()
    except OSError:
        yield None
        return
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        yield None
        return

    display = os.getenv("DISPLAY", "local").removesuffix(".0").replace("/", "_")
    path = root / f"robojon-{display}.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        try:
            sock.bind(str(path))
        except OSError:
            try:
                sock.sendto(request.encode("ascii"), str(path))
            except ConnectionRefusedError:
                # Encerrou sem limpar o socket. Nunca remover um arquivo comum.
                if not path.is_socket():
                    yield None
                    return
                path.unlink(missing_ok=True)
                sock.bind(str(path))
            except OSError:
                yield None
                return
            else:
                yield "sent"
                return
        try:
            yield sock
        finally:
            path.unlink(missing_ok=True)


def receive(sock):
    if sock is None:
        return None
    try:
        return TABS.get(sock.recv(64).decode("ascii", errors="replace"))
    except BlockingIOError:
        return None


@contextmanager
def playing():
    """Suspende o fundo também durante um jogo nativo em janela."""
    runtime = os.getenv("XDG_RUNTIME_DIR")
    marker = Path(runtime) / "robojon-playing" if runtime else None
    if marker:
        try:
            marker.write_text(str(os.getpid()))
        except OSError:
            marker = None
    try:
        yield
    finally:
        if marker:
            try:
                marker.unlink(missing_ok=True)
            except OSError:
                pass
