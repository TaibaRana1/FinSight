"""Phase 4.1 — detect Flask port conflicts before bind (M5)."""

from __future__ import annotations

import socket
from typing import Optional


def port_holder_hint(host: str, port: int) -> Optional[str]:
    """Return a short message if TCP connect to host:port succeeds (something is listening)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.4)
    try:
        result = sock.connect_ex((host, port))
        if result == 0:
            return (
                f"Port {host}:{port} is already in use. "
                "A stale Flask process may be serving an older build without /ccai. "
                "Stop the existing listener (Task Manager / netstat) or set "
                "FINSIGHT_FLASK_PORT to a free port, then restart."
            )
    except OSError:
        return None
    finally:
        sock.close()
    return None


def can_bind(host: str, port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()
