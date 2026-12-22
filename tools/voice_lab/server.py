"""InterviewForge isolated voice comparison. Single process, loopback only.
Only one-use, operator-issued synthetic subjects. Never mount in the public site.
"""

import asyncio
import base64
import hashlib
import json
import re
import sys
import time
from contextlib import suppress

import httpx
import uvicorn
import websockets
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import Response
from starlette.websockets import WebSocketDisconnect

MODEL = "qwen3.5-omni-flash-realtime"
MAX_SESSIONS = 16
MAX_SECONDS = 25
MAX_BYTES = 16_000 * 2 * 14
MAX_FRAMES = MAX_BYTES // 640 + 2  # 20 ms PCM frames + two possible partial frames
SESSION = {
    "modalities": ["text", "audio"],
    "voice": "Ethan",
    "instructions": (
        "你是中文算法面试教练。第一次收到问题时，请详细解释算法，约八十字。"
        "用户要求换一个问题时，停止旧讲解，只提出一个新的简短算法问题。"
    ),
    "turn_detection": {
        "type": "server_vad",
        "threshold": 0.5,
        "silence_duration_ms": 950,
    },
    "input_audio_transcription": {"model": "qwen3-asr-flash-realtime"},
}


class Admissions:
    """Random bearer and independent ticket must match actor, route, expiry. Fail closed."""

    def __init__(self, subjects, tickets, until):
        if not 1 <= len(tickets) <= MAX_SESSIONS or len(subjects) != len(
            set(subjects.values())
        ):
            raise ValueError("invalid capacity or actor")
        self.until = until
        self.actors = {self.digest(secret): actor for actor, secret in subjects.items()}
        self.tickets = {
            self.digest(k): (who, kind) for k, (who, kind) in tickets.items()
        }
        self.active = set()

    @staticmethod
    def digest(v):
        if not isinstance(v, str) or not re.fullmatch("[A-Za-z0-9_-]{32,80}", v):
            raise ValueError("invalid grant")
        return hashlib.sha256(v.encode()).digest()

    def claim(self, secret, ticket, kind):
        # No await between checking and consuming. Single event loop, no refund on ambiguity.
        try:
            actor = self.actors.get(self.digest(secret))
            key = self.digest(ticket)
        except ValueError:
            return None
        if (
            not actor
            or time.monotonic() >= self.until
            or self.tickets.get(key) != (actor, kind)
            or actor in self.active
        ):
            return None
        del self.tickets[key]
        self.active.add(actor)
        return actor

    def finish(self, actor):
        self.active.discard(actor)


def public_event(e):
    """Limit relay data to the events needed by the synthetic test."""
    k = e.get("type")
    if k == "response.done":
        resp = e["response"]
        return {
            "type": k,
            "response": {"status": resp["status"], "usage": resp.get("usage")},
        }
    if k == "response.audio_transcript.done":
        return {"type": k, "transcript": e.get("transcript", "")[:300]}
    if k == "conversation.item.input_audio_transcription.completed":
        return {"type": k, "transcript": e.get("transcript", "")[:150]}
    if k in (
        "input_audio_buffer.speech_started",
        "input_audio_buffer.speech_stopped",
        "session.updated",
        "response.created",
        "response.audio.done",
        "error",
    ):
        return {"type": k}
    return None


async def relay(socket, upstream):
    async def upload():
        size = 0
        n = 0
        while True:
            raw = await socket.receive_bytes()
            size += len(raw)
            n += 1
            if (
                not 2 <= len(raw) <= 1280
                or len(raw) % 2
                or size > MAX_BYTES
                or n > MAX_FRAMES
            ):
                raise ValueError("bounded PCM only")
            await upstream.send(
                json.dumps(
                    {
                        "type": "input_audio_buffer.append",
                        "audio": base64.b64encode(raw).decode(),
                    }
                )
            )

    async def download():
        turns = samples = 0
        async for payload in upstream:
            ev = json.loads(payload)
            kind = ev["type"]
            if kind == "session.created":
                await upstream.send(
                    json.dumps({"type": "session.update", "session": SESSION})
                )
            elif kind == "response.audio.delta":
                chunk = base64.b64decode(ev["delta"], validate=True)
                samples += len(chunk)
                if samples > 24_000 * 2 * 32:
                    return
                await socket.send_bytes(chunk)
            else:
                if kind == "response.created":
                    turns += 1
                    if turns > 2:
                        return
                out = public_event(ev)
                if out:
                    await socket.send_json(out)
                if kind == "error" or (kind == "response.done" and turns >= 2):
                    return

    tasks = {asyncio.create_task(upload()), asyncio.create_task(download())}
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def local_request(r):
    return (
        r.client.host == "127.0.0.1"
        and re.fullmatch(r"127\.0\.0\.1:[0-9]{4,5}", r.headers.get("host", ""))
        and r.headers.get("origin") == "http://" + r.headers["host"]
    )


def build(host, temporary, grants):
    if not re.fullmatch(r"ws-[a-z0-9]+\.cn-beijing\.maas\.aliyuncs\.com", host):
        raise ValueError("Beijing workspace required")
    if not temporary.startswith("st-"):
        raise ValueError("ephemeral credentials only")
    headers = {"Authorization": "Bearer " + temporary}
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.get("/")
    async def landing():
        return Response(
            "InterviewForge Voice Lab",
            media_type="text/plain",
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )

    @app.websocket("/pcm")
    async def pcm(ws: WebSocket):
        if not local_request(ws):
            await ws.close()
            return
        await ws.accept()
        actor = None
        try:
            async with asyncio.timeout(MAX_SECONDS):
                auth = await asyncio.wait_for(ws.receive_json(), timeout=3)
                actor = grants.claim(auth.get("auth"), auth.get("grant"), "pcm")
                if actor is None:
                    await ws.close(code=1008)
                    return
                async with websockets.connect(
                    f"wss://{host}/api-ws/v1/realtime?model={MODEL}",
                    additional_headers=headers,
                    proxy=None,
                    compression=None,
                    open_timeout=6,
                    close_timeout=1,
                    max_size=256 * 1024,
                ) as upstream:
                    await relay(ws, upstream)
        except (
            asyncio.TimeoutError,
            ValueError,
            AttributeError,
            KeyError,
            RuntimeError,
            OSError,
            websockets.WebSocketException,
            WebSocketDisconnect,
        ):
            # Never log a raw upstream exception, body, transcript or credential.
            with suppress(RuntimeError, WebSocketDisconnect, OSError):
                await ws.send_json({"type": "error"})
        finally:
            grants.finish(actor)
            with suppress(RuntimeError, WebSocketDisconnect, OSError):
                await ws.close()

    @app.post("/sdp")
    async def signal(req: Request):
        if (
            not local_request(req)
            or req.headers.get("content-type") != "application/sdp"
        ):
            raise HTTPException(403)
        actor = grants.claim(
            req.headers.get("x-lab-auth"), req.headers.get("x-lab-grant"), "sdp"
        )
        if actor is None:
            raise HTTPException(403)
        try:
            data = bytearray()
            async for part in req.stream():
                if len(data) + len(part) > 32768:
                    raise HTTPException(413)
                data.extend(part)
            offer = bytes(data)
            media = [
                v.split(b" ")[0] for v in offer.splitlines() if v.startswith(b"m=")
            ]
            if not offer.startswith(b"v=0\r\n") or sorted(media) != [
                b"m=application",
                b"m=audio",
            ]:
                raise HTTPException(400)
            try:
                async with httpx.AsyncClient(
                    timeout=6, trust_env=False, follow_redirects=False
                ) as client:
                    reply = await client.post(
                        f"https://{host}/api/v1/webrtc/realtime?model={MODEL}",
                        content=offer,
                        headers={**headers, "Content-Type": "application/sdp"},
                    )
                if reply.status_code != 200 or not reply.content.startswith(b"v=0"):
                    raise HTTPException(502)
                return Response(
                    reply.content,
                    media_type="application/sdp",
                    headers={"Cache-Control": "no-store"},
                )
            except httpx.HTTPError:
                raise HTTPException(502) from None
        finally:
            grants.finish(actor)

    return app


async def serve(config):
    ttl = min(360, int(config["ttl"]))
    grants = Admissions(config["subjects"], config["tickets"], time.monotonic() + ttl)
    app = build(config["host"], config["temporary"], grants)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=19587,
            access_log=False,
            proxy_headers=False,
            log_level="critical",
            ws_max_size=4096,
            ws_per_message_deflate=False,
            timeout_graceful_shutdown=2,
            limit_concurrency=8,
        )
    )

    async def watchdog():
        # Dedicated launcher closes stdin at the end of this isolated batch.
        try:
            await asyncio.wait_for(
                asyncio.to_thread(sys.stdin.buffer.read, 1), timeout=ttl
            )
        finally:
            server.should_exit = True

    killer = asyncio.create_task(watchdog())
    try:
        await server.serve()
    finally:
        killer.cancel()


if __name__ == "__main__":
    asyncio.run(serve(json.loads(sys.stdin.buffer.readline(32768))))
