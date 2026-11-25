"""Bounded, one-message RPC over Linux Unix-domain sockets."""
import socket
from socketserver import BaseRequestHandler, UnixStreamServer
import struct
from time import monotonic

from channel import PAYLOAD_LIMIT
from contract import MAX_MESSAGE_BYTES


def uid(connection):
    peer = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    return struct.unpack("3i", peer)[1]


def call(path, payload, *, peer_uid, timeout=12):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(path)
        if uid(client) != peer_uid:
            raise OSError("unexpected gateway service identity")
        client.sendall(payload)
        client.shutdown(socket.SHUT_WR)
        return read(client, PAYLOAD_LIMIT, timeout)


def read(connection, limit, timeout):
    deadline = monotonic() + timeout
    data = bytearray()
    while len(data) <= limit:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        connection.settimeout(remaining)
        part = connection.recv(min(4096, limit + 1 - len(data)))
        if not part:
            return bytes(data)
        data.extend(part)
    raise ValueError("oversized RPC frame")


def serve(path, peer_uid, handle, limit=MAX_MESSAGE_BYTES):
    class Handler(BaseRequestHandler):
        def handle(self):
            if uid(self.request) != peer_uid:
                return
            self.request.settimeout(2)
            try:
                response = handle(read(self.request, limit, 2))
                self.request.sendall(response)
            except (OSError, ValueError):
                return

    from pathlib import Path
    endpoint = Path(path)
    if endpoint.is_socket():
        endpoint.unlink()
    with UnixStreamServer(path, Handler) as server:
        endpoint.chmod(0o660)
        try:
            server.serve_forever()
        finally:
            endpoint.unlink(missing_ok=True)
