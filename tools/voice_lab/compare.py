"""Run only synthetic training prompts. Every test uses a new one-use ticket."""

import argparse
import asyncio
import base64
import hashlib
import json
import os
import time
import wave

import numpy as np
from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright
from server import MODEL, SESSION
from udp_route import UdpRoute

from deploy import OUT, PORTS, ROOT, Overseas, safe_env


def sample(name):
    with wave.open(str(OUT / "inputs" / (name + ".wav"))) as f:
        assert (f.getframerate(), f.getsampwidth(), f.getnchannels()) == (16000, 2, 1)
        data = f.readframes(f.getnframes())
    if not 0 < len(data) < 160000:
        raise ValueError("short synthetic recordings only")
    a = np.frombuffer(data, dtype="<i2").astype(float)
    frames = a[: len(a) // 160 * 160].reshape((-1, 160))
    nz = np.flatnonzero((frames**2).mean(1) > 150**2)
    clipped = data[max(0, (nz[0] - 8) * 320) : (nz[-1] + 1) * 320]
    expected = {
        "detail": "7497c29fb198670c58b7a7e0598c0ffae96a40cbef4539caa308fd067b0ced91",
        "barge": "943c73e2ebb2e8f3f36fff4b41baa60aaba898323d76980f13484678aada723e",
    }
    if hashlib.sha256(clipped).hexdigest() != expected[name]:
        raise ValueError(
            "Only the two verified synthetic clips may leave the workstation"
        )
    return clipped


async def trial(b, route, kind, auth, grant, sounds):
    p = await b.new_page()
    link = UdpRoute()
    use_proxy = route == "proxy" and kind == "sdp"
    r = {"mode": kind, "route": route, "model": MODEL, "chrome": b.version}
    start = time.monotonic()
    try:
        async with asyncio.timeout(32):
            if use_proxy:
                await p.expose_function("routeUDP", link.rewrite)
            await p.goto("http://127.0.0.1:" + str(PORTS[route]) + "/", timeout=4500)
            assert await p.locator("body").inner_text() == "InterviewForge Voice Lab"
            await p.evaluate(
                (ROOT / "client.js").read_text(encoding="utf8"),
                dict(
                    mode=kind,
                    auth=auth,
                    grant=grant,
                    session=SESSION,
                    proxy=use_proxy,
                    **sounds,
                ),
            )
            await p.wait_for_function(
                "()=>result.err||(result.done&&result.sound2)", timeout=27000
            )
            await p.wait_for_timeout(150)
    except (BrowserError, TimeoutError, ConnectionError) as e:
        r["error"] = type(e).__name__
    finally:
        try:
            r.update(
                await p.evaluate("""async()=>{
                const r=window.result||{},pc=window.lab?.pc;
                if(pc){
                  const stats=await pc.getStats();
                  for(let s of stats.values()){
                    if(s.type==='transport'&&s.selectedCandidatePairId){
                      const pair=stats.get(s.selectedCandidatePairId),c=stats.get(pair.remoteCandidateId);
                      r.loopback=c?.address==="127.0.0.1";r.protocol=c?.protocol;
                      r.rtt=pair.currentRoundTripTime*1000;
                    }
                    if(s.type==='inbound-rtp'&&s.kind==='audio'){
                      r.lost=s.packetsLost;r.packets=s.packetsReceived;r.jitter=s.jitter*1000
                    }
                  }
                  pc.close()
                }
                window.lab?.ws?.close();
                return r
            }""")
            )
        finally:
            await p.close()
            r["udp"] = link.finish()
    r["duration"] = round(time.monotonic() - start, 2)
    for a, b1, k in [
        ("end1", "sound1", "first_ms"),
        ("barge", "mute", "local_ms"),
        ("barge", "cancel", "cancel_ms"),
        ("barge", "recognized", "detect_ms"),
        ("end2", "sound2", "follow_ms"),
        ("offer", "answer", "sdp_ms"),
    ]:
        if a in r and b1 in r:
            r[k] = round(r[b1] - r[a], 1)
    r["ok"] = bool(
        "error" not in r
        and "err" not in r
        and r.get("status") == ["cancelled", "completed"]
        and min(r.get(x, 0) for x in ["first_ms", "follow_ms", "cancel_ms", "local_ms"])
        > 0
        and (not use_proxy or (r.get("loopback") and min(r["udp"].values()) > 1024))
    )
    return r


def make_plan(n):
    cells = [("proxy", "sdp"), ("direct", "sdp"), ("proxy", "pcm"), ("direct", "pcm")]
    return [cell for i in range(n) for cell in (cells[i:] + cells[:i])]


def reserve_local(folder, tag, count):
    """Single-host attempt ceiling. Precharge even if a test is interrupted or ambiguous."""
    import sqlite3

    if count <= 0 or count > 16:
        raise ValueError("bad batch")
    from contextlib import closing

    with closing(sqlite3.connect(folder / "attempts.sqlite", timeout=3)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS batch (tag TEXT PRIMARY KEY, n INTEGER NOT NULL)"
        )
        for path in folder.glob("*/results.json"):
            old = json.loads(path.read_text(encoding="utf8"))
            conn.execute(
                "INSERT OR IGNORE INTO batch VALUES (?,?)", (path.parent.name, len(old))
            )
        used = conn.execute("SELECT COALESCE(sum(n),0) FROM batch").fetchone()[0]
        if used + count > 24:
            raise RuntimeError(
                "Review existing lab usage before any further live comparisons"
            )
        conn.execute("INSERT INTO batch VALUES (?,?)", (tag, count))


async def main(n, tag):
    if n not in range(1, 5) or not tag.isalnum():
        raise ValueError()
    folder = OUT / tag
    folder.mkdir(parents=True, exist_ok=False)
    tmp = OUT / "browser_tmp"
    tmp.mkdir(exist_ok=True)
    os.environ["TMP"] = os.environ["TEMP"] = str(tmp)
    data = {"question": sample("detail"), "interrupt": sample("barge")}
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in data.items()}
    sounds = {k: base64.b64encode(v).decode() for k, v in data.items()}
    plan = make_plan(n)
    people = [(("alpha", "beta")[i % 2], k) for i, (_, k) in enumerate(plan)]
    reserve_local(OUT, tag, len(plan))
    app = Overseas(people)
    results = []
    try:
        app.deploy()
        async with async_playwright() as pw:
            b = await pw.chromium.launch(
                channel="chrome",
                headless=True,
                env=safe_env(),
                args=[
                    "--autoplay-policy=no-user-gesture-required",
                    "--mute-audio",
                    "--disable-background-networking",
                    "--no-proxy-server",
                ],
            )
            try:
                for i, ((route, kind), grant, (actor, _)) in enumerate(
                    zip(plan, app.tickets, people)
                ):
                    row = await trial(
                        b, route, kind, app.subjects[actor], grant, sounds
                    )
                    row.update(samples=hashes, actor=actor, index=i)
                    results.append(row)
                    (folder / "results.json").write_text(
                        json.dumps(results, indent=2, ensure_ascii=False),
                        encoding="utf8",
                    )
                    print(
                        i,
                        {
                            k: v
                            for k, v in row.items()
                            if k
                            not in (
                                "events",
                                "usage",
                                "samples",
                                "model",
                                "chrome",
                                "reply",
                                "transcript",
                            )
                        },
                        flush=True,
                    )
                    if sum(not r["ok"] for r in results) >= 4:
                        break
            finally:
                await b.close()
    finally:
        app.close()
    print("success", sum(r["ok"] for r in results), "/", len(results), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("tag")
    cli.add_argument("--rounds", type=int, default=1)
    opts = cli.parse_args()
    asyncio.run(main(opts.rounds, opts.tag))
