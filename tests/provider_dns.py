"""Resolve provider fixtures without using an external resolver or bypassing URL validation."""
import socket
from unittest.mock import patch


def fixture_dns():
    def resolve(host, port, *, type):
        assert type == socket.SOCK_STREAM
        assert host in {"example.com", "custom.example", "generativelanguage.googleapis.com"}
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("192.0.2.2", port))]

    return patch("interview_forge.ai.config_store.socket.getaddrinfo", side_effect=resolve)
