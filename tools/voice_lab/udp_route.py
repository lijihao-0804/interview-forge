"""Test-only SOCKS5 UDP transport for the Beijing WebRTC peer.
Clients only map authenticated SDP answers. No user-provided remote addresses.
DTLS/SRTP bytes are never decrypted, recorded, or logged by this adapter.
"""

import asyncio
import ipaddress
import os
import socket
from urllib.parse import urlsplit


class Bridge(asyncio.DatagramProtocol):
    def __init__(self, target, relay):
        self.header = (
            b"\0\0\0\1" + socket.inet_aton(target[0]) + target[1].to_bytes(2, "big")
        )
        self.relay = relay
        self.client = None
        self.up = self.down = 0

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, packet, addr):
        if addr == self.relay:
            if self.client and packet.startswith(self.header):
                self.transport.sendto(packet[10:], self.client)
                self.down += len(packet) - 10
        elif addr[0] == "127.0.0.1" and (not self.client or addr == self.client):
            if not self.client and packet[4:8] != b"\x21\x12\xa4\x42":
                return
            self.client = addr
            self.transport.sendto(self.header + packet, self.relay)
            self.up += len(packet)


class UdpRoute:
    def __init__(self):
        self.channels = []

    async def map_endpoint(self, host, port):
        if not ipaddress.IPv4Address(host).is_global or not 0 < port < 65536:
            raise ValueError("Public IPv4 media peer required")
        proxy = urlsplit(os.environ["HTTPS_PROXY"])
        if proxy.hostname != "127.0.0.1" or proxy.scheme != "http":
            raise ValueError("expected local mixed proxy")
        r, w = await asyncio.open_connection("127.0.0.1", proxy.port)
        try:
            w.write(b"\x05\x01\x00")
            if await r.readexactly(2) != b"\x05\x00":
                raise ConnectionError()
            w.write(b"\x05\x03\x00\x01" + bytes(6))
            if await r.readexactly(4) != b"\x05\x00\x00\x01":
                raise ConnectionError()
            addr = socket.inet_ntoa(await r.readexactly(4))
            udp_port = int.from_bytes(await r.readexactly(2), "big")
            if addr not in ("0.0.0.0", "127.0.0.1"):
                raise ConnectionError()
            tr, proto = await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: Bridge((host, port), ("127.0.0.1", udp_port)),
                local_addr=("127.0.0.1", 0),
            )
            self.channels.append((w, tr, proto))
            return tr.get_extra_info("sockname")[1]
        except BaseException:
            w.close()
            raise

    async def rewrite(self, sdp):
        # Only the test client rewrites its own transport endpoints. Never fall back silently.
        lines, ports = [], {}
        for line in sdp.strip().splitlines():
            if line.startswith("a=candidate:"):
                fields = line.split()
                if fields[2].lower() != "udp" or ":" in fields[4]:
                    continue
                dest = (fields[4], int(fields[5]))
                if dest not in ports:
                    if len(ports) >= 4:
                        raise ValueError("Too many endpoints")
                    ports[dest] = await asyncio.wait_for(self.map_endpoint(*dest), 4)
                fields[4:6] = ["127.0.0.1", str(ports[dest])]
                line = " ".join(fields)
            elif line.startswith("c=IN IP4 "):
                line = "c=IN IP4 127.0.0.1"
            elif line.startswith("a=remote-candidates:"):
                continue
            lines.append(line)
        if not ports:
            raise ValueError("No UDP ICE candidate")
        return "\r\n".join(lines) + "\r\n"

    def finish(self):
        counts = {"sent": 0, "received": 0}
        for w, t, p in self.channels:
            counts["sent"] += p.up
            counts["received"] += p.down
            t.close()
            w.close()
        return counts
