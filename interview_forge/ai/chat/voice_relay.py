"""One browser turn per connection. No retry, audio storage or business routing."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import re
import time
from contextlib import AsyncExitStack, suppress

from anyio import CancelScope, move_on_after
from starlette.websockets import WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from interview_forge.ai.chat import (
    coach_bindings,
    coach_client,
    coach_context,
    coach_text,
    voice_practice,
)
from interview_forge.ai.chat.coach_voice import Denied, Turn

READY = {"type": "ready", "input_rate": 16000, "output_rate": 24000}
CANCEL = '{"type":"cancel"}'
# The websockets DEBUG logger can include authorization headers and audio frames.
_quiet = logging.getLogger("if.coach.voice")
_quiet.disabled = True


class _Direct(connect):
    def process_redirect(self, exc):
        return exc


def upstream(binding):
    url = coach_client.base_url().replace("http://", "ws://", 1)
    return _Direct(
        url + f"conversations/{binding.conversation_id}/voice",
        additional_headers={"Authorization": "Bearer " + coach_client._token(),
                            "X-Coach-Subject": str(binding.subject),
                            "X-Voice-Request": binding.client_token},
        origin=None, proxy=None, compression=None, logger=_quiet,
        open_timeout=6, close_timeout=1, max_size=262144, max_queue=8,
    )


def _unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError
    return dict(pairs)


def packet(raw, limit=256):
    if not isinstance(raw, str) or not 0 < len(raw) <= limit:
        raise ValueError
    value = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(value, dict):
        raise TypeError
    return value


def _project(raw, *, interview=False):
    event = packet(raw, 64000)
    kind = event.get("type")
    if kind == "error":
        return {"type": "error", "code": "unavailable"}
    if event == {"type": "cancelled"}:
        return event
    text = event.get("text")
    if not isinstance(text, str) or len(text) > 12000 or not coach_text.has_body(text, markdown=False):
        raise ValueError
    # Check the actual displayed value without normalizing technical terms,
    # punctuation, corrections or negations a second time.
    coach_context.check_inputs({"message": text})
    if kind in ("transcript", "answer") and set(event) == {"type", "text"}:
        return event
    if (kind == "done" and event.get("intent") in ("tech", "control", "social")
            and set(event) == {"type", "text", "intent"}):
        return event
    if (kind == "done" and interview and event.get("intent") in ("tech", "control", "social")
            and set(event) == {"type", "text", "intent", "practice"}):
        voice_practice.progress(event["practice"])
        return event
    raise ValueError


def _interview(msg):
    # A browser can supply only the five consent fields plus local source locators.
    # Proof is added separately by the relay, after a live authorization check.
    private = {"document_refs", "repository_ref"}
    # Locators stay on the site. Their brief must still qualify for the
    # numbered, signed path even after a short edit in the voice dialog.
    brief = voice_practice.interview(
        {k:v for k,v in msg.items() if k not in private},
        require_sources=not private.isdisjoint(msg),
    )
    repository = msg.get("repository_ref")
    if "repository_ref" in msg and (
        type(repository) is not str or not re.fullmatch("[0-9a-f]{48}", repository)
        or repository in brief["role"] or repository in brief["material"]
    ):
        raise ValueError
    refs = msg.get("document_refs")
    if "document_refs" in msg:
        if type(refs) is not list or not 1 <= len(refs) <= 8:
            raise ValueError
        for ref in refs:
            if (type(ref) is not dict or set(ref) != {"id", "revision", "page", "start", "end"}
                    or any(type(ref[k]) is not str or not 1 <= len(ref[k]) <= 128 for k in ("id", "revision"))
                    or any(type(ref[k]) is not int or ref[k] < 1 for k in ("page", "start", "end"))
                    or ref["start"] > ref["end"]):
                raise ValueError
    return json.dumps(brief, ensure_ascii=False, separators=(",", ":")), refs, repository


def _signed_interview(payload: str, binding, scope_digest: str | None) -> str:
    """Sign validated numbered material once for this authenticated socket."""
    frame = json.loads(payload)
    if not frame["material"].startswith("【S"):
        return payload
    now = int(time.time())
    proof = {"issued_at": now, "expires_at": now + 60}
    if scope_digest is not None:
        proof["scope_digest"] = scope_digest
    record = {
        "subject_id": str(binding.subject),
        "conversation_id": str(binding.conversation_id),
        "request_key": binding.client_token,
        "frame": frame,
        **proof,
    }
    canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    proof["signature"] = hmac.new(
        coach_client.voice_source_key(), b"coach-voice-material-v1\n" + canonical.encode(), hashlib.sha256
    ).hexdigest()
    return json.dumps({**frame, "proof": proof}, ensure_ascii=False, separators=(",", ":"))


async def _duplex(ws, hub, turn: Turn):
    committed = False
    audio_sent = False
    terminal = False
    reported = set()
    interview = False

    async def upload():
        nonlocal committed, interview
        size = 0
        while True:
            data = await ws.receive()
            if data["type"] == "websocket.disconnect":
                raise WebSocketDisconnect()
            chunk = data.get("bytes")
            if chunk is not None:
                if committed or not 0 < len(chunk) <= 3200 or len(chunk) % 2 or size + len(chunk) > 960000:
                    raise ValueError
                if not size and not interview:
                    await asyncio.to_thread(turn.lock_practice, None)
                await asyncio.to_thread(turn.check, force=not size)
                size += len(chunk)
                await hub.send(chunk)
                continue
            first = not size and not interview
            raw = data.get("text")
            msg = packet(raw, 16384 if first else 256)
            if first and len(raw.encode("utf-8")) > 16384:
                raise ValueError
            del raw
            if msg == {"type": "cancel"}:
                return {"type": "cancelled"}
            kind = msg.get("type")
            if kind == "interview":
                if interview or size or committed:
                    raise ValueError
                try:
                    payload, refs, repository = _interview(msg)
                except (ValueError, TypeError):
                    if "repository_ref" in msg:
                        turn.deny_sources()
                    if "document_refs" in msg:
                        # Reject this frame like a mismatched document pin. No
                        # access check has established loss of the actual grant.
                        raise Denied() from None
                    raise
                digest = await asyncio.to_thread(turn.lock_practice, payload, refs, repository)
                await asyncio.to_thread(turn.check, force=False)
                interview = True
                await hub.send(_signed_interview(payload, turn.binding, digest))
                del payload, refs, repository, msg, data
                continue
            if kind in ("playback", "mute"):
                field, limit = (("first_sound_ms", 120000) if kind == "playback" else ("local_silence_ms", 5000))
                value = msg.get(field)
                if (not audio_sent or kind in reported or set(msg) != {"type", field}
                        or type(value) is not int or not 0 <= value <= limit):
                    raise ValueError
                reported.add(kind)
                await asyncio.to_thread(turn.check, force=False)
                if not terminal:
                    await hub.send(json.dumps(msg, separators=(",", ":")))
                continue
            if committed or size < 3200 or kind != "commit" or set(msg) - {"type", "endpoint_ms"}:
                raise ValueError
            if "endpoint_ms" in msg:
                elapsed = msg["endpoint_ms"]
                if not turn.continuous or type(elapsed) is not int or not 0 <= elapsed <= 10000:
                    raise ValueError
            await asyncio.to_thread(turn.check)
            committed = True
            await hub.send(json.dumps(msg, separators=(",", ":")))

    async def download():
        nonlocal audio_sent, terminal
        size = 0
        transcribed = False
        answered = False
        while True:
            raw = await hub.recv()
            if isinstance(raw, bytes):
                size += len(raw)
                if not committed or not transcribed or not raw or len(raw) % 2 or size > 48000 * 120:
                    raise ValueError
                await asyncio.to_thread(turn.check, force=not audio_sent)
                await ws.send_bytes(raw)
                audio_sent = True
            else:
                event = _project(raw, interview=interview)
                if not committed and event["type"] not in ("transcript", "error", "cancelled"):
                    raise ValueError
                # Recheck before each new disclosure, even inside the short
                # cache window used for subsequent PCM and subtitle updates.
                first = False
                if event["type"] == "transcript":
                    first = not transcribed
                    transcribed = True
                elif event["type"] in ("answer", "done") and not transcribed:
                    raise ValueError
                elif event["type"] == "answer":
                    first = not answered
                    answered = True
                terminal = event["type"] in ("done", "error", "cancelled")
                await asyncio.to_thread(turn.check, force=first or terminal)
                if terminal:
                    if event.get("practice", {}).get("finished"):
                        await asyncio.to_thread(turn.finish_practice)
                    return event
                await ws.send_json(event)

    async def monitor():
        while True:
            await asyncio.sleep(0.35)
            await asyncio.to_thread(turn.check, force=False)

    tasks = []
    finished = False
    try:
        # A peer can disconnect during the ASGI ready send itself.
        await ws.send_json(READY)
        tasks = [asyncio.create_task(f()) for f in (monitor, upload, download)]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        winner = next(t for t in tasks if t in done)
        result = winner.result()
        finished = winner is tasks[2]
        return result
    finally:
        # A browser disconnect can cancel the ASGI scope while we drain
        # the pump tasks. Still attempt exactly one bounded upstream cancel.
        with CancelScope(shield=True):
            for t in tasks:
                t.cancel()
            if not finished and not terminal:
                with suppress(Exception), move_on_after(0.5):
                    await hub.send(CANCEL)
            await asyncio.gather(*tasks, return_exceptions=True)


async def relay(ws, turn: Turn):
    await asyncio.to_thread(turn.check)
    try:
        binding = await coach_bindings.ensure_thread(turn.owner, turn.sid, turn.binding)
    except BaseException:
        await asyncio.shield(asyncio.to_thread(turn.reconcile_put))
        raise
    await asyncio.to_thread(turn.check)
    async with AsyncExitStack() as stack:
        try:
            hub = await stack.enter_async_context(upstream(binding))
        except InvalidStatus as exc:
            # Only the authenticated loopback handshake reserves 429 for
            # budget denial. Never reflect a reason, body or provider error.
            if exc.response.status_code != 429:
                raise
            await asyncio.to_thread(turn.check)
            return {"type": "error", "code": "voice_budget"}
        ready = packet(await asyncio.wait_for(hub.recv(), timeout=8))
        if ready != READY:
            raise ValueError
        await asyncio.to_thread(turn.check)
        return await _duplex(ws, hub, turn)
