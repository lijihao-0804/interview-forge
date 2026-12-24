"""Playwright operator driver for approved synthetic identities, never a site route."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import subprocess
import time
import wave
from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from .batch import Refused, digest, persist, require, verify_brief

VOICE = "/api/chat/voice"
SESSIONS = "/api/chat/sessions"


def get(ctx, url):
    # The standalone Playwright API client has no browser Fetch Metadata.
    if url == "https://hot100.xyz" + VOICE:
        return ctx.request.get(url, headers={"Origin": "https://hot100.xyz"}, max_redirects=0)
    return ctx.request.get(url, max_redirects=0)


def logout(ctx, origin):
    r = ctx.request.post(origin + "/api/logout", headers={"Origin": origin}, data={}, max_redirects=0)
    require(r.status == 201 and get(ctx, origin + "/api/me").status == 401, "revoke")


def account(ctx, origin, name):
    r = get(ctx, origin + "/api/me")
    require(r.status == 200 and r.json()["username"] == name and r.json()["role"] == "user", "identity")


def login(browser, origin, username, password, width):
    require(
        re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{3,4}|https://hot100\.xyz", origin)
        and re.fullmatch("ifev3_[a-f0-9]{18}", username),
        "identity",
    )
    ctx = browser.new_context(viewport={"width": width, "height": 860}, locale="zh-CN")
    try:
        r = ctx.request.post(
            origin + "/api/login",
            headers={"Origin": origin},
            data={"username": username, "password": password},
            max_redirects=0,
        )
        require(r.status == 201, "identity")
        account(ctx, origin, username)
        return ctx
    except BaseException:
        try:
            if ctx.cookies(origin):
                logout(ctx, origin)
        finally:
            ctx.close()
        raise


def screenshot(locator, dest, name):
    # Do not expose the other synthetic cases via the history rail.
    masks = locator.locator("#sessionPanel, #sessionDrawer")
    persist(dest / (name + ".png"), locator.screenshot(timeout=5000, mask=[masks]))


PICKS = {"sequence", "bars", "table"}


def capture_surface(page, dest, card, state, phase):
    """Capture what is selected now, never the next control we plan to use."""
    kind = state["type"]
    if kind in PICKS:
        target = card.locator('button[aria-pressed="true"]')
        require(target.count() == 1, "selection")
        current = card.locator("button[aria-pressed]").nth(state[phase])
        require(current.get_attribute("aria-pressed") == "true", "selection")
    elif kind == "graph":
        target = card.locator(".coach-diagram svg")
    elif kind == "trace":
        target = card.locator(".coach-cell[aria-current]")
    else:
        target = card.locator("iframe" if kind == "animation" else ".teach-stage")
    geometry = target.evaluate("e=>window.checkComponentSurface(e)")
    # Retain the actual failed frame too. Never substitute a later interaction.
    screenshot(page, dest, f"block-{state['block']}-{phase}")
    require(geometry, "offscreen_component")
    state[phase + "_visible"] = geometry
    if kind in PICKS or kind in {"graph", "trace"}:
        require(geometry["full"], "component_clipped")
        geometry["selected"] = target.get_attribute("aria-label") if kind == "graph" else target.inner_text()
        if kind == "table":
            geometry["row"] = target.locator("xpath=ancestor::tr").locator("td").all_inner_texts()


def exercise_ui(page, dest, evidence):
    view = evidence.get("interactive_view")
    require(isinstance(view, dict) and view.get("blocks"), "no_component")
    area = page.locator(".message.assistant .teach-reply")
    cards = area.locator(":scope > .coach-unit-card, :scope > .coach-player")
    try:
        cards.nth(len(view["blocks"]) - 1).wait_for(timeout=6000)
    except PlaywrightTimeout as exc:
        raise Refused("component_render_timeout") from exc
    require(cards.count() == len(view["blocks"]), "component_count")
    blocks = evidence["components"] = []
    for i in range(cards.count()):
        card = cards.nth(i)
        kind = card.get_attribute("data-kind")
        if not kind:
            launch = card.locator(".teach-launch")
            if launch.get_attribute("aria-expanded") != "true":
                launch.click()
            kind = "animation" if card.locator("iframe").count() else "example"
        require(kind == view["blocks"][i]["type"], "component_kind")
        if not i:
            # The controls can be visible while the actual diagram is below the fold.
            # Reveal the real frame before changing the selection. Only the rAF
            # observer may set componentPaint, including after a scroll.
            try:
                page.evaluate("window.revealFirstComponent()")
                page.wait_for_function("!!window.componentPaint", timeout=6000)
            except PlaywrightTimeout as exc:
                raise Refused("component_render_timeout") from exc
        state = {"block": i, "type": kind}
        blocks.append(state)
        if kind in PICKS:
            cells = card.locator("button[aria-pressed]")
            before = cells.evaluate_all("xs=>xs.findIndex(x=>x.getAttribute('aria-pressed')==='true')")
            require(before >= 0, "selection")
            target = (before + 1) % cells.count()
            control = cells.nth(target)
        elif kind == "graph" and len(view["blocks"][i]["steps"]) == 1:
            before = target = 0
        else:
            if kind == "animation":
                frame = card.locator("iframe")
                frame.scroll_into_view_if_needed()
                expect(frame).to_be_visible()
                expect(frame).to_have_attribute("sandbox", "allow-scripts")
                expect(card).to_have_attribute("aria-busy", "false")
                doc = card.frame_locator("iframe")
                control = doc.locator(".dk-seek:visible,.legacy-progress input[type=range]:visible")
            else:
                control = card.locator("input[type=range]:visible")
            expect(control).to_be_visible()
            low, high, value = control.evaluate("e=>[+e.min,+e.max,e.valueAsNumber]")
            before = value - low
            target = before + 1 if high > value else max(0, before - 1)
        state.update(before=before, summary=card.inner_text())
        capture_surface(page, dest, card, state, "before")
        if target == before:
            state["static"] = True
            continue
        control.scroll_into_view_if_needed()
        expect(control).to_be_in_viewport()
        if kind in PICKS:
            control.click()
            expect(control).to_have_attribute("aria-pressed", "true")
            expect(cells.nth(before)).to_have_attribute("aria-pressed", "false")
        else:
            control.press("ArrowRight" if target > before else "ArrowLeft")
            expect(control).to_have_value(str(target + low))
        state.update(after=target, after_summary=card.inner_text())
        capture_surface(page, dest, card, state, "after")
    require(any("after" in block for block in blocks), "static_ui")


def text_round(page, peer, origin, name, lookup, case, dest, evidence, sent):
    ctx = page.context
    sid = page.locator(".session-item.active").get_attribute("data-session")
    require(re.fullmatch("coach_[a-f0-9]{32}", sid), "scope")
    base = origin + SESSIONS + "/" + sid
    history = base + "/messages"
    require(get(ctx, history).json()["items"] == [], "scope")
    require(get(peer, history).status == 404, "isolation")
    evidence["peer_history_denied"] = True
    bound = lookup(name, sid=sid)
    sent["url"] = base + "/stream"
    if case.kind == "ui":
        page.evaluate(Path(__file__).with_name("render.js").read_text("utf8"))
    page.locator("#messageInput").fill(case.prompt)
    with page.expect_response(lambda r: r.url == sent["url"]) as req:
        page.locator("#messageInput").press("Enter")
    r = req.value
    evidence["http"] = r.status
    require(r.status != 429, "budget")
    require(
        r.ok
        and r.headers.get("content-type", "").startswith("text/event-stream")
        and not any(k.startswith("x-agenthub-") for k in r.headers),
        "stream",
    )
    page.wait_for_function(
        """() => {
          const t = window.__interviewForgeStreamDiagnostics.timings;
          const phase = document.querySelector('#status').dataset.phase;
          return t.done != null || (t.dispatch != null && phase === 'ready') ||
            ['failure','check','retry'].includes(phase);
        }""",
        timeout=120000,
    )
    timings = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
    if "recovered" in timings:
        page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
        timings = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
    evidence["timings_ms"] = timings
    require("done" in timings, "no_terminal")
    messages = get(ctx, history).json()["items"]
    require(
        [m["role"] for m in messages] == ["user", "assistant"] and messages[0]["content"] == case.prompt,
        "isolation",
    )
    final = messages[1]["content"]
    metadata = messages[1]["metadata"]
    backend = metadata["usage"]["backend"]
    require(backend in {"agenthub", "site_animation"} and final.strip(), "backend")
    receipt = lookup(name, sid=sid, key=sent["body"]["client_request_id"])
    require(
        all(receipt[k] == bound[k] for k in ("subject_id", "conversation_id"))
        and receipt["final_sha256"] == digest(final.encode()),
        "scope",
    )
    require(bool(receipt.get("run_id")) == (backend == "agenthub"), "run")
    evidence.update(
        answer=final,
        backend=backend,
        usage=metadata["usage"],
        interactive_view=metadata.get("interactive_view"),
    )
    persist(dest / "binding.json", receipt)
    if backend == "agenthub":
        persist(
            dest / "proof.json",
            {"case_key": case.key, **{k: receipt[k] for k in ("subject_id", "conversation_id", "run_id")}},
        )
    bubble = page.locator(".message.assistant .bubble")
    require(bubble.evaluate("el=>el._rawText") == final, "display")
    # A tall diagram can scroll the finalized text out of view in the same
    # frame. Neither the ledger nor the independent component clock depends on
    # that optional text visibility signal. Never synthesize finalFrame.
    if case.kind == "text":
        try:
            page.wait_for_function("window.__interviewForgeStreamDiagnostics.timings.finalFrame!=null", timeout=4000)
        except PlaywrightTimeout:
            pass
    evidence["timings_ms"] = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
    evidence["delta_count"] = page.evaluate("window.__interviewForgeStreamDiagnostics.delta_count")
    evidence["ttfb_ms"] = page.evaluate("""() => {
      const r = performance.getEntriesByType("resource").find(e=>e.name.endsWith("/stream"));
      return r ? Math.round(r.responseStart-r.requestStart) : null;
    }""")
    key = sent["body"]["client_request_id"]
    status = base + "/requests/" + key
    require(get(peer, status).status == 404, "isolation")
    completed = get(ctx, status).json()
    require(
        completed["status"] == "completed" and completed["message_id"] == metadata["stream_message_id"],
        "duplicate",
    )
    evidence["peer_receipt_denied"] = True
    # A paid run is never submitted twice, even if the first browser response was lost.
    # Exercise replay only against the completed ledger of the loopback smoke fixture.
    if origin.startswith("http://127.0.0.1:"):
        replay = ctx.request.post(sent["url"], headers={"Origin": origin}, data=sent["body"], max_redirects=0)
        require(replay.status == 200, "replay")
        frames = replay.text().replace("\r\n", "\n").split("\n\n")
        text = "".join(
            json.loads(line[5:])["delta"]
            for f in frames
            if f.startswith("event: message.delta\n")
            for line in f.split("\n")
            if line.startswith("data:")
        )
        require(
            text == final
            and sum(f.startswith("event: message.done\n") for f in frames) == 1
            and lookup(name, sid=sid, key=key) == receipt,
            "duplicate",
        )
        evidence["replay_identical"] = True
    screenshot(page, dest, "final")
    if case.kind == "text":
        require(evidence["timings_ms"].get("finalFrame") is not None, "final_not_visible")
    if case.kind == "ui":
        page.evaluate("window.startedActing=true")
        try:
            exercise_ui(page, dest, evidence)
        except PlaywrightTimeout as exc:
            raise Refused("component_interaction_timeout") from exc
        except AssertionError as exc:
            raise Refused("component_interaction_failed") from exc
        finally:
            evidence["timings_ms"] = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
            paint = page.evaluate("window.componentPaint || null")
            if paint:
                evidence["timings_ms"]["renderFrame"] = paint["ms"]
                evidence["first_component"] = paint
        require(paint, "offscreen_component")


def export_wave(dest, audio):
    """Decode the actual post-gain MediaRecorder track, never the provider's download."""
    pcm = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-f",
            "webm",
            "-i",
            "pipe:0",
            "-ac",
            "1",
            "-ar",
            "24000",
            "-f",
            "s16le",
            "pipe:1",
        ],
        check=True,
        input=audio,
        capture_output=True,
        timeout=20,
    ).stdout
    require(pcm and max(map(abs, memoryview(pcm).cast("h"))) > 150, "silent_recording")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    persist(dest / "playback.wav", buf.getvalue())
    return round(len(pcm) / 48)


def voice_round(page, peer, origin, name, lookup, case, dest, evidence, sent):
    ctx = page.context
    control = page.locator("#voiceAction")
    frames = evidence["ws"] = {
        "sockets": 0,
        "up_bytes": 0,
        "down_bytes": 0,
        "commit": 0,
        "done": 0,
        "ready": 0,
    }
    wire = hashlib.sha256()
    terminal = []
    last_transcript = None
    t = {}

    def observe(ws):
        frames["sockets"] += 1

        def upstream(data):
            if isinstance(data, bytes):
                wire.update(data)
                frames["up_bytes"] += len(data)
                return
            packet = json.loads(data)
            if packet["type"] == "interview":
                try:
                    verify_brief(packet, case.brief, frames, evidence)
                except Refused:
                    frames["scope_error"] = True
            elif packet["type"] == "commit":
                frames["commit"] += 1
                t["commit"] = time.perf_counter()
            elif packet["type"] == "playback":
                frames["reported_ms"] = packet["first_sound_ms"]

        def downstream(data):
            nonlocal last_transcript
            if isinstance(data, bytes):
                frames["down_bytes"] += len(data)
                return
            packet = json.loads(data)
            if packet["type"] == "ready":
                frames["ready"] += 1
            elif packet["type"] == "transcript":
                last_transcript = packet["text"]
            elif packet["type"] == "done":
                frames["done"] += 1
                terminal.append(packet["text"])
                if case.brief and isinstance(packet.get("practice"), dict):
                    frames["practice_round"] = packet["practice"].get("round")
                frames["done_ms"] = round(1000 * (time.perf_counter() - t["commit"]))
            elif packet["type"] == "error":
                frames["error"] = packet.get("code")

        ws.on("framesent", upstream)
        ws.on("framereceived", downstream)

    page.on("websocket", observe)
    page.locator("#voiceOpen").click()
    expect(control).to_have_text("同意并开始说话")
    try:
        if case.brief:
            opt_in = page.locator("#voiceInterview")
            agree = page.locator("#voicePracticeConsent")
            expect(opt_in).not_to_be_checked()
            opt_in.check()
            page.locator("#voiceRole").fill(case.brief.role)
            page.locator("#voiceStyle").select_option(case.brief.style)
            page.locator("#voiceMaterial").fill(case.brief.material)
            expect(agree).not_to_be_checked()
            expect(control).to_be_disabled()
            agree.check()
            expect(control).to_be_enabled()
        control.click()
        page.wait_for_function(
            "window.feedClip!==undefined && document.querySelector('#voiceState').textContent==='正在听'"
        )
        page.wait_for_function("document.querySelector('#voicePanel').dataset.phase!=='opening'")
        limit = time.monotonic() + 12
        while (
            (not frames["ready"] or (case.brief and not evidence.get("brief_consent")))
            and not (frames.get("scope_error") or frames.get("error"))
            and time.monotonic() < limit
        ):
            page.wait_for_timeout(40)
        require(frames.get("error") != "voice_budget", "budget")
        require(frames["ready"] == 1, "ready")
        require(
            not frames.get("scope_error") and bool(evidence.get("brief_consent")) == bool(case.brief), "scope"
        )
        panel = sent["panel"]
        receipt = lookup(name, panel=panel)
        require(receipt["request_id"] and receipt["conversation_id"] == sent["cid"], "scope")
        persist(dest / "binding.json", receipt)
        persist(
            dest / "proof.json",
            {
                "case_key": case.key,
                "voice_singleton": True,
                "subject_id": receipt["subject_id"],
                "conversation_id": receipt["conversation_id"],
            },
        )
        denied = peer.request.post(
            origin + VOICE, data={"op": "check", "panel": panel}, headers={"Origin": origin}, max_redirects=0
        )
        require(denied.status in (403, 404), "isolation")
        evidence["peer_panel_denied"] = True
        page.evaluate("raw=>window.feedClip(raw)", base64.b64encode(case.pcm).decode())
        page.wait_for_timeout(160)
        # If admission was slow and the recording deadline already fired,
        # clicking the repurposed action would interrupt or start another turn.
        submit = page.get_by_role("button", name="说完了", exact=True)
        require(not frames["commit"] and submit.is_visible(), "recording_deadline")
        submit.click()
        page.wait_for_function(
            """() => ['idle','dismiss','revoke'].includes(
            document.querySelector('#voicePanel').dataset.phase)""",
            timeout=110000,
        )
        screenshot(page.locator("#voicePanel"), dest, "final")
        transcript = page.locator("#voiceTranscript")
        reply = page.locator("#voiceAnswer")
        evidence["transcript"] = transcript.text_content()
        answer = reply.text_content()
        require(
            transcript.is_visible() and reply.is_visible() and last_transcript == evidence["transcript"]
            and last_transcript and last_transcript.strip() and terminal == [answer] and answer and answer.strip(),
            "voice_terminal",
        )
        evidence["answer"] = terminal[0]
        if case.brief:
            require(frames.get("practice_round") == 1, "interview_round")
            expect(page.locator("#voiceRole")).to_have_value("")
            expect(page.locator("#voiceMaterial")).to_have_value("")
        require(
            frames["sockets"] == frames["commit"] == frames["done"] == 1
            and frames["up_bytes"] >= len(case.pcm)
            and frames["down_bytes"] > 0,
            "audio",
        )
        # A source can fail after a real first sound. The panel deliberately
        # keeps the confirmed text then; do not score a recording of a prefix.
        require(page.locator("#voiceState").text_content() == "回答结束", "playback_incomplete")
    finally:
        try:
            if frames["up_bytes"]:
                evidence["up_pcm_sha256"] = wire.hexdigest()
            output = page.evaluate("window.finishClip()")
            audio = base64.b64decode(output.pop("playback"))
            evidence["playback"] = output
            if audio:
                persist(dest / "playback.webm", audio)
                output["recorded_ms"] = export_wave(dest, audio)
        finally:
            if page.locator("#voicePanel").is_visible():
                page.locator("#voiceClose").click()
            expect(page.locator("#voicePanel")).not_to_be_visible()
            for _ in range(25):
                if not get(ctx, origin + VOICE).json()["active"]:
                    evidence["closed"] = True
                    break
                page.wait_for_timeout(100)
            require(evidence.get("closed"), "revoke")
            require(not frames.get("scope_error"), "scope")
            require(frames.get("error") != "voice_budget", "budget")
    require(output["released"] and output["first_sound_ms"] is not None and audio, "playback")


def execute(browser, origin, accounts, lookup, case, dest, evidence):
    """Two provisioned test logins only. The lookup is an out-of-browser operator callback."""
    require(len(accounts) == 2 and len({n for n, _ in accounts}) == 2, "identity")
    (name, password), (other, other_password) = accounts if case.width == 1280 else reversed(accounts)
    with ExitStack() as stack:
        ctx = login(browser, origin, name, password, case.width)
        stack.callback(ctx.close)
        stack.callback(logout, ctx, origin)
        peer = login(browser, origin, other, other_password, case.width)
        stack.callback(peer.close)
        stack.callback(logout, peer, origin)
        sent = {}
        errors = []

        def guard(route):
            req = route.request
            if not req.url.startswith(origin + "/"):
                return route.abort()
            try:
                if req.url.endswith("/stream") and req.method == "POST":
                    data = req.post_data_json
                    require(
                        case.kind != "voice" and "body" not in sent and req.url == sent["url"], "duplicate"
                    )
                    require(
                        set(data) == {"message", "client_request_id"} and data["message"] == case.prompt,
                        "scope",
                    )
                    sent["body"] = data
                elif req.url == origin + VOICE and req.method == "POST":
                    data = req.post_data_json
                    if data["op"] == "ticket":
                        require(case.kind == "voice" and "panel" not in sent, "duplicate")
                        active = lookup(name, panel=data["panel"])
                        require(not active.get("request_id"), "scope")
                        sent.update(panel=data["panel"], cid=active["conversation_id"])
            except Exception:  # noqa: BLE001 - block malformed or unauthorized browser requests
                errors.append("scope")
                return route.abort()
            return route.continue_()

        # Create the single-turn container before loading the page. A new
        # context has no last-session preference, including on narrow screens.
        if case.kind != "voice":
            created = ctx.request.post(
                origin + SESSIONS, headers={"Origin": origin}, data={}, max_redirects=0
            )
            require(created.status == 201, "scope")
            empty = created.json()["id"]
            require(re.fullmatch("coach_[a-f0-9]{32}", empty), "scope")
        ctx.route("**/*", guard)
        page = ctx.new_page()
        page.set_default_timeout(12000)
        if case.kind == "voice":
            page.add_init_script(path=Path(__file__).with_name("playback.js"))
        else:
            page.add_init_script("window.__INTERVIEW_FORGE_STREAM_DIAGNOSTICS__=true")
        page.goto(origin + "/pages/ai-assistant.html", wait_until="domcontentloaded")
        page.locator("#send:enabled").wait_for()
        if case.kind != "voice":
            require(
                page.locator(".session-item.active").get_attribute("data-session") == empty
                and not page.locator("#messages .message").count(),
                "isolation",
            )
        try:
            (voice_round if case.kind == "voice" else text_round)(
                page, peer, origin, name, lookup, case, dest, evidence, sent
            )
        finally:
            require(not errors, "scope")
            account(ctx, origin, name)
