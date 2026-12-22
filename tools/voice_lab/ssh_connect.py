"""OpenSSH ProxyCommand for this lab's local HTTP proxy, no logging."""

import os
import socket
import sys
import threading
from urllib.parse import urlsplit


def connect():
    host, port = sys.argv[1:]
    proxy = urlsplit(os.environ["HTTPS_PROXY"])
    if proxy.hostname != "127.0.0.1" or proxy.scheme != "http" or port != "22":
        raise ValueError("Expected loopback HTTP proxy for SSH")
    peer = socket.create_connection(("127.0.0.1", proxy.port), timeout=8)
    peer.sendall(
        f"CONNECT {host}:22 HTTP/1.1\r\nHost: {host}:22\r\n\r\n".encode("ascii")
    )
    head = bytearray()
    while not head.endswith(b"\r\n\r\n"):
        c = peer.recv(1)
        if not c or len(head) > 4096:
            raise ConnectionError()
        head.extend(c)
    if head.split()[1] != b"200":
        raise ConnectionError()
    peer.settimeout(None)
    peer.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def upload():
        while chunk := os.read(0, 32768):
            peer.sendall(chunk)
        peer.shutdown(socket.SHUT_WR)

    threading.Thread(target=upload, daemon=True).start()
    while chunk := peer.recv(32768):
        sys.stdout.buffer.write(chunk)
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    connect()
