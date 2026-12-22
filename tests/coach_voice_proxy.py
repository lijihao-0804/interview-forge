"""Offline TLS acceptance for the site's exact production origin.

Chrome has no DNS and only a loopback CONNECT endpoint. That endpoint
terminates TLS itself and can ONLY open the ephemeral local Uvicorn socket.
No global CA changes, nginx installation or real users/providers are needed.
"""

import asyncio
import base64
import hashlib
import os
import secrets
import ssl
import threading
from contextlib import ExitStack, contextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from tests import coach_voice_browser as lab

SITE = "hot100.xyz"
LOOP = "127.0.0.1"


def certificate():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, SITE)])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(minutes=15))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(SITE)]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "ephemeral.pem"
        path.write_bytes(
            cert.public_bytes(pem)
            + key.private_bytes(
                pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
            )
        )
        context.load_cert_chain(path)
    public = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return context, base64.b64encode(hashlib.sha256(public).digest()).decode("ascii")


async def pipe(src, dst):
    while data := await src.read(65536):
        dst.write(data)
        await dst.drain()


@contextmanager
def proxy(tls, site_port):
    counts = {"control": 0, "upgrade": 0}
    ready = threading.Event()
    loop = asyncio.SelectorEventLoop()
    port = []
    stop = asyncio.Event()

    async def accept(client, output):
        target = None
        try:
            initial = await asyncio.wait_for(client.readuntil(b"\r\n\r\n"), 5)
            if initial.split(b"\r\n", 1)[0] != b"CONNECT hot100.xyz:443 HTTP/1.1":
                return
            output.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
            await output.drain()
            await output.start_tls(tls, ssl_handshake_timeout=5)
            head = await asyncio.wait_for(client.readuntil(b"\r\n\r\n"), 8)
            first, *headers = head[:-4].split(b"\r\n")
            method, path, _ = first.split()
            if not path.startswith(b"/") or method not in (b"GET", b"POST"):
                return
            # One request per TLS channel, or an upgraded bidirectional stream.
            keep = []
            names = {}
            for field in headers:
                k, v = field.split(b":", 1)
                k = k.lower()
                names[k] = v.strip()
                if k not in {
                    b"connection",
                    b"upgrade",
                    b"forwarded",
                    b"x-real-ip",
                } and not k.startswith(b"x-forwarded-"):
                    keep.append(field)
            if names.get(b"host") != b"hot100.xyz":
                return
            if path == b"/api/chat/voice/stream":
                if (
                    names.get(b"origin") != b"https://hot100.xyz"
                    or names.get(b"upgrade") != b"websocket"
                ):
                    return
                counts["upgrade"] += 1
                keep.extend([b"Connection: upgrade", b"Upgrade: websocket"])
            else:
                if path == b"/api/chat/voice":
                    counts["control"] += 1
                keep.append(b"Connection: close")
            keep.extend([b"X-Real-IP: 192.0.2.4", b"X-Forwarded-Proto: https"])
            reader, target = await asyncio.open_connection(LOOP, site_port)
            target.write(b"\r\n".join([first, *keep, b"", b""]))
            await target.drain()
            tasks = [
                asyncio.create_task(pipe(client, target)),
                asyncio.create_task(pipe(reader, output)),
            ]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        except (ValueError, OSError, asyncio.IncompleteReadError, asyncio.TimeoutError):
            pass
        finally:
            if target:
                target.close()
            output.close()
            with suppress(OSError, asyncio.TimeoutError):
                await asyncio.wait_for(output.wait_closed(), 1)

    async def serve():
        async with await asyncio.start_server(accept, LOOP, 0) as server:
            port.append(server.sockets[0].getsockname()[1])
            ready.set()
            await stop.wait()
        others = asyncio.all_tasks() - {asyncio.current_task()}
        for task in others:
            task.cancel()
        await asyncio.gather(*others, return_exceptions=True)

    thread = threading.Thread(
        target=loop.run_until_complete, args=(serve(),), daemon=True
    )
    thread.start()
    try:
        assert ready.wait(5)
        yield port[0], counts
    finally:
        loop.call_soon_threadsafe(stop.set)
        thread.join(6)
        assert not thread.is_alive()
        loop.close()


def main():
    tls, pin = certificate()
    with ExitStack() as stack:
        site = lab.AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        temporary = site.auth_db.parent
        key = secrets.token_hex(32)
        hub = lab.Hub(key)
        port = stack.enter_context(lab.serve(hub.app))
        stack.enter_context(
            patch.dict(
                os.environ,
                IF_CHAT_BACKEND="agenthub",
                IF_VOICE_ENABLED="1",
                IF_COACH_TOKEN=key,
                IF_COACH_LOOPBACK_PORT=str(port),
                FORWARDED_ALLOW_IPS=LOOP,
            )
        )
        local = stack.enter_context(lab.serve(lab.app))
        bridge, counts = stack.enter_context(proxy(tls, local))
        pw = stack.enter_context(lab.sync_playwright())
        chrome = pw.chromium.launch(
            channel="chrome",
            headless=True,
            proxy={"server": f"http://{LOOP}:{bridge}"},
            args=[
                "--mute-audio",
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--disable-background-networking",
                "--disable-quic",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                "--ignore-certificate-errors-spki-list=" + pin,
            ],
        )
        stack.callback(chrome.close)
        shots = lab.SHOTS / "local-tls"
        shots.mkdir(parents=True, exist_ok=True)
        stack.enter_context(patch.object(lab, "SHOTS", shots))
        try:
            for width in (1280, 390):
                lab.run(chrome, "https://" + SITE, site, width, hub)
        finally:
            print("TLS observations", counts, "mock turns", len(hub.turns), flush=True)
        assert counts["upgrade"] == len(hub.requests) == 6 and counts["control"] >= 12
        assert not hub.threads and all("first" in t for t in hub.turns)
    assert not temporary.exists()
    print("Loopback TLS and WSS", counts, "temporary database removed")


if __name__ == "__main__":
    main()
