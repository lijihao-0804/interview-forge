"""No-network contracts for the isolated InterviewForge comparison."""

import asyncio
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server
from udp_route import Bridge, UdpRoute

from deploy import Overseas


class LabTest(unittest.TestCase):
    def setUp(self):
        self.actor = "A" * 40
        self.other = "B" * 40
        self.k = "C" * 40
        self.k2 = "D" * 40
        self.ad = server.Admissions(
            {"a": self.actor, "b": self.other},
            {self.k: ("a", "sdp"), self.k2: ("a", "pcm")},
            time.monotonic() + 10,
        )
        self.orig = "http://127.0.0.1:19588"
        self.api = server.build(
            "ws-fake.cn-beijing.maas.aliyuncs.com", "st-dummy", self.ad
        )
        self.client = TestClient(self.api, base_url=self.orig)
        self.h = {
            "origin": self.orig,
            "content-type": "application/sdp",
            "x-lab-auth": self.actor,
            "x-lab-grant": self.k,
        }

    def test_unknown_actor_binding(self):
        self.assertIsNone(self.ad.claim(self.other, self.k, "sdp"))
        self.assertIsNone(self.ad.claim(None, self.k, "sdp"))
        self.assertIsNone(self.ad.claim("x", self.k, "sdp"))

    def test_bound_route_single_use_and_concurrency(self):
        self.assertIsNone(self.ad.claim(self.actor, self.k, "pcm"))
        self.assertEqual(self.ad.claim(self.actor, self.k, "sdp"), "a")
        self.assertIsNone(self.ad.claim(self.actor, self.k2, "pcm"))
        self.ad.finish("a")
        self.assertIsNone(self.ad.claim(self.actor, self.k, "sdp"))
        self.assertEqual(self.ad.claim(self.actor, self.k2, "pcm"), "a")

    def test_budget_survives_restart_and_does_not_refund_unknown(self):
        import tempfile

        from compare import reserve_local

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            reserve_local(directory, "one", 16)
            reserve_local(directory, "two", 8)
            with self.assertRaises(RuntimeError):
                reserve_local(directory, "three", 1)

    def test_expiry(self):
        self.ad.until = time.monotonic() - 1
        self.assertIsNone(self.ad.claim(self.actor, self.k, "sdp"))

    def test_batch_cap(self):
        with self.assertRaises(ValueError):
            Overseas([("a", "pcm")] * 17)

    def test_cannot_redirect_or_accept_long_key(self):
        for host, key in [
            ("localhost", "st-fake"),
            ("ws-x.cn-beijing.maas.aliyuncs.com", "sk-test"),
        ]:
            with self.assertRaises(ValueError):
                server.build(host, key, self.ad)

    def test_no_cross_origin(self):
        reply = self.client.post(
            "/sdp", headers={**self.h, "origin": "https://other.invalid"}, content=b""
        )
        self.assertEqual(reply.status_code, 403)

    def test_bounded_pcm(self):
        class Client:
            async def receive_bytes(self):
                return bytes(1300)

        class Provider:
            count = 0

            def __aiter__(self):
                return self

            async def __anext__(self):
                await asyncio.sleep(1)
                raise StopAsyncIteration()

            async def send(self, data):
                self.count += 1

        p = Provider()
        asyncio.run(server.relay(Client(), p))
        self.assertEqual(p.count, 0)

    def test_sdp_size_and_replay(self):
        with patch.object(server, "local_request", return_value=True):
            self.assertEqual(
                self.client.post(
                    "/sdp", headers=self.h, content=bytes(34000)
                ).status_code,
                413,
            )
            self.assertEqual(
                self.client.post("/sdp", headers=self.h, content=b"").status_code, 403
            )

    def test_credential_leak_filter(self):
        self.assertEqual(
            server.public_event({"type": "error", "key": "secret"}), {"type": "error"}
        )
        self.assertIsNone(
            server.public_event({"type": "session.created", "key": "secret"})
        )

    def test_non_media_peer_rejected(self):
        with self.assertRaises(ValueError):
            asyncio.run(
                UdpRoute().rewrite("a=candidate:1 1 UDP 1 127.0.0.1 1000 typ host")
            )

    def test_real_sdp_wrong_owner_and_origin(self):
        # Simulated ASGI client must look like one of the two forwarded loopback clients.
        from starlette.requests import Request

        r = Request(
            {
                "type": "http",
                "client": ("127.0.0.1", 52344),
                "headers": [
                    (b"host", b"127.0.0.1:19588"),
                    (b"origin", b"http://127.0.0.1:19588"),
                ],
            }
        )
        self.assertTrue(server.local_request(r))
        r.scope["client"] = ("192.0.2.1", 50000)
        self.assertFalse(server.local_request(r))
        with patch.object(server, "local_request", return_value=True):
            wrong = {**self.h, "x-lab-auth": self.other}
            self.assertEqual(
                self.client.post("/sdp", headers=wrong, content=b"").status_code, 403
            )
            self.assertEqual(
                self.client.post(
                    "/sdp", headers=self.h, content=b"v=0\r\nm=video 9\r\n"
                ).status_code,
                400,
            )
            self.assertEqual(
                self.client.post("/sdp", headers=self.h, content=b"").status_code, 403
            )

    def test_pcm_wrong_user_denied_before_upstream(self):
        from starlette.websockets import WebSocketDisconnect

        with (
            patch.object(server, "local_request", return_value=True),
            patch.object(server.websockets, "connect") as upstream,
        ):
            with self.client.websocket_connect("/pcm") as ws:
                ws.send_json({"auth": self.other, "grant": self.k2})
                with self.assertRaises(WebSocketDisconnect) as seen:
                    ws.receive_json()
                self.assertEqual(seen.exception.code, 1008)
            upstream.assert_not_called()

    def test_duplicate_subject_and_overallocation(self):
        with self.assertRaises(ValueError):
            server.Admissions(
                {"a": self.actor, "b": self.actor},
                {self.k: ("a", "sdp")},
                time.monotonic() + 10,
            )
        with self.assertRaises(ValueError):
            server.Admissions(
                {"a": self.actor},
                {str(i).zfill(40): ("a", "pcm") for i in range(17)},
                time.monotonic() + 10,
            )

    def test_pcm_budget_includes_vad_silence(self):
        self.assertGreaterEqual(server.MAX_FRAMES, server.MAX_BYTES // 640)
        self.assertEqual(server.MAX_BYTES, 14 * 32000)

    def test_udp_unrelated_packets_ignored(self):
        b = Bridge(("1.1.1.1", 1234), ("127.0.0.1", 1200))
        b.datagram_received(b"bogus", ("127.0.0.1", 11))
        b.datagram_received(b"bogus", ("192.0.2.1", 11))
        self.assertIsNone(b.client)


if __name__ == "__main__":
    unittest.main()
