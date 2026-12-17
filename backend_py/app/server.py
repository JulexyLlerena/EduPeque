import asyncio
import socket
import sys

import uvicorn

from app.core.config import get_settings


def create_server_socket(port: int) -> socket.socket:
    """Crea un socket dual-stack (IPv4 + IPv6) exclusivo para evitar conflictos en localhost."""
    try:
        sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("::", port))
        sock.listen(128)
        sock.setblocking(False)
        return sock
    except OSError as exc:
        sock.close()
        raise RuntimeError(
            f"El puerto {port} ya está siendo utilizado por otro proceso (por ejemplo, Node.js). "
            f"Detén el proceso anterior en el puerto {port} antes de iniciar FastAPI para que "
            f"http://localhost:{port} no sea redirigido al servidor antiguo. Detalle: {exc}"
        ) from exc


def main() -> None:
    settings = get_settings()
    settings.validate_startup()

    server_socket = create_server_socket(settings.port)
    config = uvicorn.Config(
        "app.main:app",
        host="::",
        port=settings.port,
        reload=False,
    )
    server = uvicorn.Server(config)

    try:
        if sys.platform == "win32":
            asyncio.run(
                server.serve(sockets=[server_socket]),
                loop_factory=asyncio.SelectorEventLoop,
            )
        else:
            asyncio.run(server.serve(sockets=[server_socket]))
    finally:
        server_socket.close()


if __name__ == "__main__":
    main()
