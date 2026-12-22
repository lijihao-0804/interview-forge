"""Local operator's synthetic PCM client. Never opens a microphone."""

import asyncio
import hashlib
import json
import struct
import time
import wave
from pathlib import Path

import websockets

CLOCK = time.perf_counter
Q_SHA = "98537c93bed8ed74b1c3a66a973920afcd6eafda324d39bf4945a0181fabb7ec"
KEY_SHA = "f73fa06f5286da5bfbdd75d7562e195cf596befabe1595f9cbd3cac0d2780b6e"


def synthesize(root):
    import synthesize

    private = root / "holdout31"
    q = (private / "questions.json").read_bytes()
    if (
        hashlib.sha256(q).hexdigest() != Q_SHA
        or hashlib.sha256((private / "key.json").read_bytes()).hexdigest() != KEY_SHA
    ):
        raise RuntimeError("holdout mismatch")
    questions = json.loads(q)
    synthesize.SCRIPTS = {x["id"]: x["text"] for x in questions}
    if set(synthesize.SCRIPTS) != {f"h{i:02}" for i in range(1, 11)}:
        raise ValueError("unexpected ids")
    synthesize.OUT = private
    synthesize.main()


def clip(path):
    with wave.open(str(path)) as f:
        if f.getparams()[:3] != (1, 2, 16000):
            raise ValueError("mono PCM16/16k required")
        pcm = f.readframes(f.getnframes())
    active = [i for i in range(0, len(pcm) - 319, 320) if audible(pcm[i : i + 320])]
    pcm = pcm[max(0, active[0] - 2560) : active[-1] + 320]
    if not 3200 <= len(pcm) <= 512000:
        raise ValueError("duration")
    return [pcm[i : i + 1280] for i in range(0, len(pcm), 1280)]


def audible(block):
    return (
        sum(x * x for (x,) in struct.iter_unpack("<h", block)) > 150**2 * len(block) / 2
    )


def socket(port, auth, ticket, wrong=False):
    return websockets.connect(
        f"ws://127.0.0.1:{port}/api/v1/voice-lab/media",
        origin="https://invalid.example" if wrong else f"http://127.0.0.1:{port}",
        additional_headers={"X-Lab-Auth": auth, "X-Lab-Grant": ticket},
        proxy=None,
        compression=None,
        close_timeout=1,
    )


async def deny(port, auth, ticket, wrong=False):
    async with socket(port, auth, ticket, wrong) as ws:
        try:
            await ws.recv()
        except websockets.ConnectionClosed as e:
            if e.rcvd and e.rcvd.code == 1008:
                return
        raise AssertionError("isolation")


async def run(port, subject, ticket, frames, dest, barge=None):
    stats = {"audio_sha": hashlib.sha256(b"".join(frames)).hexdigest(), "packets": []}
    output = bytearray()
    start = CLOCK()
    first = cancel = None
    if barge:
        # 10ms detector; the same fixed interruption is played in each condition.
        pcm = b"".join(barge)
        offset = next(
            i for i in range(0, len(pcm) - 319, 320) if audible(pcm[i : i + 320])
        )
        stats["interrupt_sha"] = hashlib.sha256(pcm).hexdigest()
    async with socket(port, subject, ticket) as ws:
        ready = await ws.recv()
        if ready != "ready":
            return {**stats, **json.loads(ready)}
        t = CLOCK()
        stats["setup_ms"] = round((t - start) * 1000, 1)
        n = 0
        for block in frames:
            n += len(block)
            await asyncio.sleep(max(0, t + n / 32000 - CLOCK()))
            await ws.send(block)
        end = CLOCK()
        await ws.send("end")

        async def interrupt():
            nonlocal cancel
            await asyncio.sleep(0.35 + offset / 32000)
            for i in range(offset, len(pcm) - 319, 320):
                await asyncio.sleep(0.01)
                if audible(pcm[i : i + 320]):
                    cancel = CLOCK()
                    await ws.send("cancel")
                    break

        trigger = None
        try:
            while True:
                block = await ws.recv()
                now = CLOCK()
                if isinstance(block, bytes):
                    if cancel:
                        stats["discarded"] = stats.get("discarded", 0) + len(block)
                        continue
                    if first is None:
                        first = now
                        stats["packet_ms"] = round((now - end) * 1000, 1)
                        if barge:
                            trigger = asyncio.create_task(interrupt())
                    stats["packets"].append(
                        [round((now - first) * 1000, 1), len(block)]
                    )
                    output.extend(block)
                elif block == "muted" and cancel:
                    stats["mute_ack_ms"] = round((now - cancel) * 1000, 1)
                else:
                    stats.update(json.loads(block))
                    stats["complete_ms"] = round((now - end) * 1000, 1)
                    if cancel:
                        stats["cancel_ack_ms"] = round((now - cancel) * 1000, 1)
                    break
        finally:
            if trigger and not trigger.done():
                trigger.cancel()
    if output:
        # Earliest sound available for continuous ideal playout, including leading silence.
        for i in range(0, len(output) - 479, 480):
            if audible(output[i : i + 480]):
                n = 0
                for ms, size in stats["packets"]:
                    n += size
                    if n >= i + 480:
                        stats["sound_ms"] = round(
                            stats["packet_ms"] + max(ms, i / 48), 1
                        )
                        break
                break
        stats["output_s"] = len(output) / 48000
        with wave.open(str(dest.with_suffix(".wav")), "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", "NONE"))
            audio.writeframes(output)
    return stats


if __name__ == "__main__":
    synthesize(Path(__file__).resolve().parents[2] / "output" / "voice-lab")
