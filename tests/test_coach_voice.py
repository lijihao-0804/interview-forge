"""Real IF HTTP + ASGI WebSocket, synthetic users and a local transport double."""
import asyncio
import json
import os
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

from starlette.websockets import WebSocketDisconnect

from interview_forge.ai.chat import coach_client, voice_relay
from interview_forge.services.auth import (
    connect_auth,
    create_session,
    create_user,
    destroy_session,
)
from tests import test_coach_turns

ORIGIN = "http://127.0.0.1:8765"
CONTROL = ORIGIN + "/api/chat/voice"
WS = CONTROL.replace("http:", "ws:") + "/stream"


class Echo:
    def __init__(self, binding):
        self.binding = binding
        self.got = []
        self.hold = False
        self.queue = asyncio.Queue()
        self.queue.put_nowait(json.dumps(voice_relay.READY))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def recv(self):
        return await self.queue.get()

    async def send(self, packet):
        self.got.append(packet)
        if packet == '{"type":"commit"}':
            for item in [{"type":"transcript","text":"synthetic prompt"},
                         {"type":"answer","text":"合成"}, b"\x77\x00",
                         {"type":"done","text":"合成回答","intent":"tech"}]:
                if self.hold and isinstance(item, dict) and item["type"] == "done":
                    return
                self.queue.put_nowait(item if isinstance(item, bytes) else json.dumps(item))


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.base = test_coach_turns.CoachTurnTests()
        self.addCleanup(self.base.doCleanups)
        self.base.setUp()
        self.client = self.base.client
        self.calls = []
        os.environ.update(IF_VOICE_ENABLED="1")
        os.environ.pop("IF_COACH_LOOPBACK_PORT", None)
        self.fake = patch.object(voice_relay, "upstream", self.connect)
        self.fake.start()
        self.addCleanup(self.fake.stop)

    def connect(self, binding):
        self.calls.append(Echo(binding))
        return self.calls[-1]

    def post(self, **body):
        return self.client.post(CONTROL, headers={"origin": ORIGIN}, json=body)

    def open(self):
        self.scope = self.client.get(CONTROL).json()["scope"]
        r = self.post(op="open", consent=True, scope=self.scope)
        self.assertEqual(r.status_code, 200)
        self.panel = r.json()["panel"]

    def ticket(self):
        return self.post(op="ticket", panel=self.panel).json()["ticket"]

    def socket(self, **kw):
        return self.client.websocket_connect(WS, headers={"origin": ORIGIN, **kw})

    def test_success_reuse_separate_from_text_no_storage(self):
        self.open()
        for i in range(2):
            ticket = self.ticket()
            with self.socket() as ws:
                ws.send_json({"type":"start","ticket":ticket})
                self.assertEqual(ws.receive_json(), voice_relay.READY)
                self.assertEqual(self.post(op="ticket", panel=self.panel).status_code, 409)
                ws.send_bytes(b"\0\1"*1600)
                ws.send_json({"type":"commit"})
                self.assertEqual(ws.receive_json(), {"type":"transcript","text":"synthetic prompt"})
                self.assertEqual(ws.receive_json(), {"type":"answer","text":"合成"})
                self.assertEqual(ws.receive_bytes(), b"\x77\x00")
                self.assertEqual(ws.receive_json(), {"type":"done","text":"合成回答","intent":"tech"})
            with self.socket() as ws:
                ws.send_json({"type":"start","ticket":ticket})
                self.assertEqual(ws.receive_json()["code"], "revoked")
        a, b = [hub.binding for hub in self.calls]
        self.assertEqual(a.subject, b.subject)
        self.assertEqual(a.conversation_id, b.conversation_id)
        self.assertEqual(a.thread_id, b.thread_id)
        self.assertNotEqual(a.client_token, b.client_token)
        self.assertRegex(a.client_token, "^[a-f0-9]{32}$")
        self.assertEqual(len(self.base.hub.calls), 1)
        with closing(connect_auth()) as db:
            text = db.execute("SELECT conversation_id FROM coach_conversations WHERE session_id=?",
                              (self.base.sid,)).fetchone()
            self.assertNotEqual(text[0], str(a.conversation_id))
            self.assertFalse(db.execute("SELECT 1 FROM coach_learning_grants").fetchone())
        with closing(sqlite3.connect(self.base.db)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 0)
        self.assertTrue(self.post(op="close", panel=self.panel).json()["closed"])
        self.assertEqual(self.base.hub.calls[-1][0], "DELETE")
        self.assertEqual(self.post(op="ticket", panel=self.panel).status_code, 403)

    def test_same_origin_opt_in_and_identity(self):
        for url, headers in ((WS, {}), (WS, {"origin":"null"}), (WS, {"origin":ORIGIN+"x"}),
                             (WS, {"origin":"http://localhost:8765"}), (WS+"?id=0", {"origin":ORIGIN})):
            with self.assertRaises(WebSocketDisconnect), self.client.websocket_connect(url, headers=headers):
                self.fail("bad handshake")
        scope = self.client.get(CONTROL).json()["scope"]
        for body in [{"consent":1},{"consent":False},{"consent":True,"subject":"other"}]:
            self.assertEqual(self.post(op="open", scope=scope, **body).status_code, 403)
        self.open()
        self.assertEqual(self.post(op="open", scope=scope, consent=True).status_code, 409)
        ticket = self.ticket()
        other = create_user("VoiceBob", "password-2")
        self.client.cookies.clear()
        with self.assertRaises(WebSocketDisconnect), self.socket():
            self.fail("anonymous")
        for user in (other, self.base.site.user):
            self.client.cookies.clear()
            self.client.cookies.set("forge_session", create_session(int(user["id"])))
            self.assertEqual(self.post(op="ticket", panel=self.panel).status_code, 403)
            self.assertEqual(self.post(op="revoke", scope=scope).status_code, 403)
            with self.socket() as ws:
                ws.send_json({"type":"start","ticket":ticket})
                self.assertEqual(ws.receive_json()["code"], "revoked")
        self.assertFalse(self.calls)

    def test_cancel_revoke_and_expired_login(self):
        self.open()
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":self.ticket()})
            self.assertEqual(ws.receive_json(), voice_relay.READY)
            ws.send_json({"type":"cancel"})
            self.assertEqual(ws.receive_json(), {"type":"cancelled"})
        self.assertEqual(self.calls[-1].got, [voice_relay.CANCEL])
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":self.ticket()})
            self.assertEqual(ws.receive_json(), voice_relay.READY)
            self.assertTrue(self.post(op="revoke", scope=self.scope).json()["closed"])
            self.assertEqual(ws.receive_json()["code"], "revoked")
        self.open()
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":self.ticket()})
            self.assertEqual(ws.receive_json(), voice_relay.READY)
            destroy_session(self.base.site.token)
            self.assertEqual(ws.receive_json()["code"], "revoked")
        with closing(connect_auth()) as db:
            self.assertFalse(db.execute("SELECT 1 FROM coach_voice_panels").fetchone())
            self.assertTrue(db.execute("SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL "
                                       "AND delivered_at IS NULL AND conversation_id=?",
                                       (str(self.calls[-1].binding.conversation_id),)).fetchone())

    def test_media_bounds_and_error_redaction(self):
        self.open()
        for packet in (b"", b"0", b"0"*3202, '{"type":"commit"}',
                       '{"type":"commit","history":[]}', '{"type":"cancel","type":"commit"}'):
            with self.socket() as ws:
                ws.send_json({"type":"start","ticket":self.ticket()})
                self.assertEqual(ws.receive_json(), voice_relay.READY)
                (ws.send_bytes if isinstance(packet, bytes) else ws.send_text)(packet)
                self.assertEqual(ws.receive_json(), {"type":"error","code":"unavailable"})
            self.assertEqual(self.calls[-1].got, [voice_relay.CANCEL])
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":self.ticket()})
            self.assertEqual(ws.receive_json(), voice_relay.READY)
            for _ in range(301):
                ws.send_bytes(bytes(3200))
            self.assertEqual(ws.receive_json()["type"], "error")
        self.assertEqual(len(self.calls[-1].got), 301)
        self.assertEqual(voice_relay._project('{"type":"error","code":"internal","secret":"hidden"}'),
                         {"type":"error","code":"unavailable"})
        with self.assertRaises(ValueError):
            voice_relay._project('{"type":"done","text":"x","intent":"tech","run_id":"hidden"}')

    def test_rotation_revokes_old_socket_and_rejects_stale_panel(self):
        self.open()
        bob = create_user("VoiceSwitch", "password-2")
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":self.ticket()})
            self.assertEqual(ws.receive_json(),voice_relay.READY)
            switched = self.client.post(ORIGIN+"/api/login",headers={"origin": ORIGIN},
                                        json={"username":bob["username"],"password":"password-2"})
            self.assertEqual(switched.status_code,201)
            ws.send_bytes(bytes(3200))
            self.assertEqual(ws.receive_json()["code"],"revoked")
        self.assertEqual(self.calls[0].got, [voice_relay.CANCEL])
        self.assertEqual(self.post(op="ticket",panel=self.panel).status_code,403)

    def test_lost_socket_does_not_retry_and_expired_ticket_does_not_start(self):
        self.open()
        expired = self.ticket()
        with closing(connect_auth()) as db:
            db.execute("UPDATE coach_voice_panels SET ticket_until=0")
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":expired})
            self.assertEqual(ws.receive_json()["code"],"revoked")
        self.assertFalse(self.calls)
        ticket = self.ticket()
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":ticket})
            self.assertEqual(ws.receive_json(),voice_relay.READY)
            ws.close()
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":ticket})
            self.assertEqual(ws.receive_json()["code"],"revoked")
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0].got,[voice_relay.CANCEL])
        self.assertTrue(self.ticket())

    def test_settings_and_endpoint_fail_closed(self):
        for key, value in (("IF_VOICE_ENABLED","0"), ("IF_COACH_TOKEN",""), ("IF_CHAT_BACKEND","legacy"),
                           ("IF_COACH_LOOPBACK_PORT","18184/other"), ("IF_COACH_LOOPBACK_PORT","443")):
            with patch.dict(os.environ, {key:value}):
                self.assertFalse(self.client.get(CONTROL).json()["available"])
                with self.assertRaises(WebSocketDisconnect), self.socket():
                    self.fail("bad config")
        with patch.dict(os.environ, IF_COACH_LOOPBACK_PORT="18184"):
            self.assertEqual(coach_client.base_url(), "http://127.0.0.1:18184/api/v1/coach/")

    def test_measurements_only_for_playing_turn(self):
        self.open()
        playback = {"type":"playback","first_sound_ms":345}
        mute = {"type":"mute","local_silence_ms":1}
        for bad in (None, playback, {**mute,"score":5}, {**mute,"local_silence_ms":True},
                    {**mute,"local_silence_ms":-1}, {**mute,"local_silence_ms":5001}):
            with self.socket() as ws:
                ws.send_json({"type":"start","ticket":self.ticket()})
                self.assertEqual(ws.receive_json(), voice_relay.READY)
                hub = self.calls[-1]
                hub.hold = True
                ws.send_bytes(bytes(3200))
                ws.send_json({"type":"commit"})
                ws.receive_json()
                ws.receive_json()
                self.assertEqual(len(ws.receive_bytes()), 2)
                ws.send_json(playback)
                ws.send_json(bad or mute)
                if not bad:
                    ws.send_json({"type":"cancel"})
                self.assertEqual(ws.receive_json()["type"], "error" if bad else "cancelled")
                self.assertEqual([json.loads(p) for p in hub.got[2:-1]], [playback] if bad else [playback, mute])
                self.assertEqual(hub.got[-1], voice_relay.CANCEL)
        with self.socket() as ws:
            ws.send_json({"type":"start","ticket":self.ticket()})
            ws.receive_json()
            ws.send_json(playback)
            self.assertEqual(ws.receive_json()["type"], "error")
            self.assertEqual(self.calls[-1].got, [voice_relay.CANCEL])
