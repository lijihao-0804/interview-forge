# InterviewForge voice comparison lab

This experimental tool uses its own transient FastAPI app. It does not install a route in the public site and never opens the application databases. Run only on the approved lab host with the approved synthetic prompts. No permanent key is shipped to the VPS or browser.

## What is measured

- In PCM mode Chrome sends timed 16 kHz samples over a private WebSocket to the VPS. The relay supplies a fixed prompt and connects to Qwen Omni over a server-side WebSocket. The client schedules the returned 24 kHz PCM.
- In SDP mode Chrome exchanges an audio-only WebRTC offer and answer through the VPS, then sends encrypted media to the provider over UDP. A data channel carries model events. The remote service no longer controls the track after the handshake.
- Both modes use the same Qwen 3.5 Omni Flash Realtime model, Ethan voice, server VAD at 950 ms, synthetic Chinese question about level-order traversal, and the same spoken request to change questions. Optional input ASR is for observation. No separate text model or TTS is called.
- The comparison uses fresh isolated Chrome contexts without mic access. Both paths to the VPS run through dedicated, authenticated loopback SSH forwards. The proxy arm uses the local HTTP CONNECT endpoint for SSH. For WebRTC, the test adapter additionally sends its own authenticated SDP peer's encrypted datagrams through SOCKS5 UDP ASSOCIATE. It checks the selected loopback candidate and actual bidirectional byte counts. Local proxy policy can still choose the same egress. This does not establish a particular Internet exit country.
- First sound measures the last sent voiced input to the first above-threshold decoded block in Web Audio. Local mute measures a synthetic two-frame gate. Cancellation measures the provider's cancelled response event, including network delay. The second latency starts at the end of the interrupting utterance. This is not a microphone-to-loudspeaker or public HTTPS latency test.
- Completion requires a cancelled first response, a completed second response and both sounds in the right order. Review the actual second question in every case. A timeout or ambiguous outcome is not automatically retried.

## Limits

A batch has at most 16 non-replayable grants, scoped to a synthetic actor and transport. The operator's local ledger precharges the whole batch and limits the series to 24 sessions, including earlier result folders. The relay limits incoming audio to 14 seconds, output to 32 seconds, time to 25 seconds and responses to two. Never treat a session limit, short credential TTL or client timer as a hard currency cap. Cancelled responses can lack usage. Verify billing with the provider before opening this to users.

The provider's temporary token inherits the issuer's permissions. Use a dedicated, restricted workspace for a real deployment. B handles signalling only. A client that controls its data channel may change instructions and continue generating after signalling. Do not use the client as the billing authority. Before public deployment require trusted lifecycle control, verified usage and enforcement of per-person duration/concurrency. Otherwise keep the relay authoritative. Neither prototype loads real account sessions, personal content, production cookies or saved audio.

## Operator procedure

Run from the InterviewForge repository root. Requires Windows, Chrome, OpenSSH, a preverified SSH host alias, a mixed HTTP/SOCKS5 loopback proxy in HTTPS_PROXY and a Python 3.11+ environment. The site host uses the existing isolated Python environment with FastAPI, Uvicorn, websockets and httpx. Client dependencies additionally include numpy, Playwright, and pywin32 for local sample generation. The server binds only to 127.0.0.1:19587 under a transient systemd dynamic user. Source exists only in a private runtime directory, with a 370-second watchdog. The client reserves loopback ports 19588 and 19589. There is no global service enablement, public port, site restart or database migration.

```powershell
python -B tools/voice_lab/test_lab.py
python -B tools/voice_lab/synthesize.py
python -B tools/voice_lab/deploy.py
```

The first line is local only. Synthesis writes two files under the ignored output/voice-lab/inputs directory and refuses overwrites. SAPI versions may produce different samples. The paid client refuses unknown audio hashes. The last command is a no-model smoke deployment, which checks reachability and authorization and tears itself down.

For an explicitly authorized paid run set VOICE_LAB_HOST to the Beijing workspace hostname, and VOICE_LAB_KEY via a secure process environment. The operator exchanges it locally for a short-lived token. Do not put a secret in source, terminal history, or a URL. Use a fresh alphanumeric tag each time.

```powershell
python -B tools/voice_lab/compare.py trial01 --rounds 3
python -B tools/voice_lab/summarize.py trial01
```

The operator keeps the synthetic transcripts, timing events and token counts under ignored output/voice-lab. Do not publish those receipts. No raw SDP, provider key, test grant or model audio is written. The summary counts only usage records supplied by the service and shows successful-session medians with minimum and maximum. A provider-side billing export is the source of truth.

## AgentHub-managed voice generation

The independent generation comparison uses the original direct SSH transport and the
existing PCM player. Run the launcher in the AgentHub repository under
`benchmarks/voice_lab`. That operator owns credentials, spending reservations,
models, routing, context admission and retrieval. This repository supplies the
synthetic media client, subject-bound relay and 70 offline public study cards.
No user history, credentials, microphone data or private archives are needed.

The relay consumes a subject-bound, one-use grant after checking the exact origin
and path. Each frame must match a previously authorized synthetic clip. It mutes
before cancelling the model. The scripts do not register routes in the study site.
For local interruption replay, run `interrupt_player.py FOLDER` with the operator's
A/B/C WAV and timing JSON receipts. It feeds actual chunks through client.js in
an isolated Chrome audio graph and measures post-gate PCM, excluding loudspeaker
hardware. Timing and recordings stay out of version control.
