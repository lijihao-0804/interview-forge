"""InterviewForge synthetic-only admission and media relay. No provider credentials."""

import asyncio
import hashlib
import hmac
import json
from contextlib import suppress


def authorize(headers, grants, origin, path):
    if path != "/api/v1/voice-lab/media" or headers.get("Origin") != origin:
        return
    ticket = headers.get("X-Lab-Grant", "")
    grant = grants.get(ticket)
    if not grant or not hmac.compare_digest(
        headers.get("X-Lab-Auth", "").encode(), grant["subject"].encode()
    ):
        return
    return grants.pop(ticket)


async def relay(ws, grants, origin, create):
    grant = authorize(ws.request.headers, grants, origin, ws.request.path)
    if not grant:
        await ws.close(1008)
        return
    turn = create(grant["arm"])
    streaming = asyncio.Event()
    muted = False

    async def source():
        await ws.send("ready")
        for digest in grant["frames"]:
            block = await ws.recv()
            if not isinstance(block, bytes) or not hmac.compare_digest(
                hashlib.sha256(block).hexdigest(), digest
            ):
                raise ValueError("wrong clip")
            yield block
        if await ws.recv() != "end":
            raise ValueError("expected end")
        streaming.set()

    async def sink(data):
        if not muted:
            await ws.send(data)

    async def watch():
        await streaming.wait()
        return await ws.recv()

    answer = asyncio.create_task(turn.run(source, sink))
    control = asyncio.create_task(watch())
    try:
        done, _ = await asyncio.wait(
            (answer, control), return_when=asyncio.FIRST_COMPLETED
        )
        if control in done:
            muted = True
            if control.result() != "cancel":
                raise ValueError("control refused")
            await ws.send("muted")
            await turn.interrupt(answer)
        await ws.send(json.dumps(turn.result, ensure_ascii=False))
    finally:
        for task in (answer, control):
            if not task.done():
                task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await task
