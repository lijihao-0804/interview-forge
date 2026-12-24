"""Loopback fixture for tests.coach_eval_v3_browser --spoken --wav <synthetic speech>."""

import asyncio
import json
import subprocess
import wave
from unittest.mock import patch

from tools.if_eval_v3 import browser
from tools.if_eval_v3.batch import require

TRANSCRIPT = "我想问线程池。\n更正，是阻塞队列。"
ANSWER = "先检查退出条件。\n不能只看队列长度，还要核对生产端是否已停止。"


def prepare_spoken(stack, hub, raw):
    # Reuse the supplied synthetic utterance at the negotiated output rate.
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "pipe", "-f", "wav",
         "-i", "pipe:0", "-ar", "24000", "-ac", "1", "-f", "s16le", "pipe:1"],
        input=raw, check=True, capture_output=True, timeout=10,
    ).stdout[4800:38400]
    require(len(pcm) == 33600 and max(map(abs, memoryview(pcm).cast("h"))) > 300, "fixture")

    async def response(ws, _result):
        for text in ("我想问进程池。", TRANSCRIPT):
            await ws.send_json({"type": "transcript", "text": text})
        await ws.send_json({"type": "answer", "text": ANSWER.splitlines()[0]})
        await ws.send_bytes(pcm)
        await asyncio.sleep(1.15)  # two 700 ms segments separated by a real drain
        await ws.send_json({"type": "answer", "text": ANSWER})
        await ws.send_bytes(pcm)
        await asyncio.sleep(0.1)
        await ws.send_json({"type": "done", "intent": "tech", "text": ANSWER})

    original = browser.voice_round

    def exercise(page, *args):
        if len(hub.requests) < 2:
            # The second 24 kHz output fails. Leave the 16 kHz input intact.
            page.evaluate("""() => {
              const start = AudioBufferSourceNode.prototype.start;
              let count = 0;
              AudioBufferSourceNode.prototype.start = function(...args) {
                if (this.buffer?.sampleRate === 24000 && ++count === 2) throw Error("fixture");
                return start.call(this,...args);
              };
            }""")
        return original(page, *args)

    hub.on_commit = response
    stack.enter_context(patch.object(browser, "voice_round", exercise))


def verify_spoken(folder, rows, proof, hub):
    require(len(rows) == len(proof) == len(hub.requests) == 4, "count")
    require(len({p["subject_id"] for p in proof}) == 2, "isolation")
    require(len({p["conversation_id"] for p in proof}) == 4, "duplicate")
    for i, row in enumerate(rows):
        dest = folder / row["case_key"]
        evidence = json.loads((dest / "evidence.json").read_text("utf8"))
        require(row.get("error") == ("playback_incomplete" if i < 2 else None), "outcomes")
        require(row["status"] == ("failed" if i < 2 else "ok"), "status")
        require(evidence["peer_panel_denied"] and evidence["closed"] and evidence["playback"]["released"], "scope")
        require(evidence["transcript"] == TRANSCRIPT and evidence["answer"] == ANSWER, "terminal")
        require(evidence["playback"]["first_sound_ms"] is not None, "sound")
        require(evidence["ws"]["sockets"] == evidence["ws"]["commit"] == evidence["ws"]["done"] == 1, "count")
        require("playback.wav" in row["files"], "recording")
        metrics = json.loads((dest / "audio-timing.json").read_bytes())
        require(metrics["pcm_matches"] == (i >= 2) and metrics["drained"], "samples")
        require(metrics["queue"]["sources"] == (1 if i < 2 else 2), "queued")
        require(metrics["upload"]["onset_ms"] is not None, "upload")
        if i >= 2:
            require(metrics["recording"]["longest_quiet_ms"] >= 180, "pause")
            require(metrics["queue"]["max_schedule_gap_ms"] >= 180, "schedule")
        with wave.open(str(dest / "playback.wav")) as clip:
            require((clip.getnchannels(), clip.getsampwidth(), clip.getframerate()) == (1, 2, 24000), "format")
            pcm = memoryview(clip.readframes(clip.getnframes())).cast("h")
            require(max(map(abs, pcm[:24000])) > 150, "first")
            require((max(map(abs, pcm[26400:]), default=0) > 150) == (i >= 2), "continuation")
