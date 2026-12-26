"""Manual, local-only project interview input for a synchronous Playwright page.

Call setup(page) once before opening the microphone. The caller opens the
project panel, reviews the material and explicitly checks consent. Call
speak(page, LINES[i]) once per turn, waiting for the product's reply to finish
before the next call. No app API, socket, playback or consent logic is mocked.
"""

from base64 import b64encode
from functools import lru_cache

LINES = (
    "请开始面试，问我第一个问题。",
    "更正一下，我只负责缓存过期的边界验证，没有实现底层淘汰算法。",
    "结束面试并复盘。",
)
_LEAD_MS, _TAIL_MS = 320, 400


@lru_cache(maxsize=len(LINES))
def _pcm(text):
    """An in-process Chinese desktop voice writing only to a memory stream."""
    import pythoncom
    from win32com.client.dynamic import Dispatch

    def create(name):
        return Dispatch(
            pythoncom.CoCreateInstance(
                name, None, pythoncom.CLSCTX_INPROC_SERVER, pythoncom.IID_IDispatch
            )
        )

    voice = stream = fmt = token = None
    pythoncom.CoInitialize()
    try:
        voice = create("SAPI.SpVoice")
        stream = create("SAPI.SpMemoryStream")
        fmt = create("SAPI.SpAudioFormat")
        fmt.Type = 18  # SAFT16kHz16BitMono
        stream.Format = fmt
        voice.AllowAudioOutputFormatChangesOnNextSet = False
        voice.AudioOutputStream = stream
        token = create("SAPI.SpObjectToken")
        token.SetId(
            r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices\Tokens\TTS_MS_ZH-CN_HUIHUI_11.0"
        )
        voice.Voice = token
        voice.Speak(text, 16)  # SVSFIsNotXML, synchronous
        data = bytes(stream.GetData())
        if (
            stream.Format.Type != 18
            or len(data) % 2
            or not 3200 <= len(data) <= 25 * 32000
            or max(map(abs, memoryview(data).cast("h"))) < 512
        ):
            raise RuntimeError("Invalid or silent SAPI signal")
        return data
    finally:
        voice = stream = fmt = token = None
        pythoncom.CoUninitialize()


_INSTALL = """() => {
  if (!['127.0.0.1','localhost','[::1]'].includes(location.hostname) ||
      !Array.isArray(window.voiceTracks) || voiceTracks.length ||
      !navigator.mediaDevices || !document.querySelector('#voicePanel') || window.__projectInput)
    throw Error('Expected a fresh local voice page before microphone access');

  let armed = false, ctx, sink, track, source;
  // Replace the existing wrapper as well. Never request a physical device,
  // even if audio setup fails or the product unexpectedly asks a second time.
  Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {value: async constraints => {
    if (!armed || track || !constraints?.audio || constraints.video)
      throw Error('Unexpected capture');
    armed = false;
    ctx = new AudioContext({sampleRate:48000, latencyHint:'interactive'});
    sink = ctx.createMediaStreamDestination();
    sink.channelCount = 1;
    track = sink.stream.getAudioTracks()[0];
    voiceTracks.push(track);
    await ctx.resume();
    return sink.stream;
  }, writable:false, configurable:false});

  window.__projectInput = {
    arm() {
      const panel = document.querySelector('#voicePanel');
      if (armed || ctx || !panel.open || voiceContinuous.checked || panel.hasAttribute('data-continuous') ||
          voiceAction.disabled || voiceTracks.some(t => t.readyState === 'live'))
        throw Error('Expected an idle manual panel');
      const phase = panel.dataset.phase;
      if (phase === 'consent' && voicePracticeConsent.checked && voiceInterview.checked &&
          voiceStyle.value === 'project' || phase === 'idle' && !voiceProgress.hidden) {
        armed = true;
        return phase;
      }
      throw Error('Confirm the project interview or wait for playback to finish');
    },
    async feed({pcm,lead,tail}) {
      if (!track?.enabled || track.readyState !== 'live' || ctx.state !== 'running' ||
          voicePanel.dataset.phase !== 'recording') throw Error('No live synthetic track');
      const bytes = Uint8Array.from(atob(pcm), c => c.charCodeAt(0));
      const input = new Int16Array(bytes.buffer);
      const buffer = ctx.createBuffer(1, input.length + 16*(lead+tail), 16000);
      const samples = buffer.getChannelData(0);
      for (let i=0; i<input.length; i++) samples[i+16*lead] = input[i]/32768;
      source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(sink); // No connection to AudioContext.destination.
      await new Promise((resolve,reject) => {
        const timer = setTimeout(() => reject(Error('Synthetic playback timed out')), buffer.duration*1000+3000);
        source.onended = () => {clearTimeout(timer); resolve();};
        source.start();
      });
      if (track.readyState !== 'live' || voicePanel.dataset.phase !== 'recording')
        throw Error('Recording interrupted; refusing to click another action');
    },
    clear() {
      armed = false;
      source?.disconnect();
      track?.stop();
      const closing = ctx?.close();
      ctx = sink = track = source = null;
      return closing;
    }
  };
}"""


def setup(page):
    """Install once on the loaded local page. Fail before any turn if SAPI is unavailable."""
    page.evaluate(_INSTALL)
    for text in LINES:
        _pcm(text)


def speak(page, text):
    """Start and submit exactly one manual turn. Never retry or wait for a model result."""
    if text not in LINES:
        raise ValueError(
            "Only the three approved synthetic interview lines are supported"
        )
    pcm = _pcm(text)
    phase = page.evaluate("() => window.__projectInput.arm()")
    try:
        page.locator(f'#voicePanel[open][data-phase="{phase}"] #voiceAction').click(
            timeout=3500
        )
        submit = page.locator(
            '#voicePanel[open][data-phase="recording"] #voiceAction'
        ).filter(has_text="说完了")
        submit.wait_for(state="visible", timeout=12000)
        page.evaluate(
            "opts => window.__projectInput.feed(opts)",
            {
                "pcm": b64encode(pcm).decode("ascii"),
                "lead": _LEAD_MS,
                "tail": _TAIL_MS,
            },
        )
        submit.click(timeout=1500)
        page.wait_for_function(
            """() => !voicePanel.open ||
            !['recording','finishing'].includes(voicePanel.dataset.phase)""",
            timeout=10000,
        )
        if not page.evaluate("""() => voicePanel.open &&
                ['waiting','playing','idle','summary'].includes(voicePanel.dataset.phase) &&
                voiceTracks.every(t=>t.readyState==='ended')"""):
            raise RuntimeError("Manual submission not confirmed; do not retry")
        return {
            "speech_ms": round(len(pcm) / 32),
            "lead_ms": _LEAD_MS,
            "tail_ms": _TAIL_MS,
        }
    finally:
        page.evaluate("() => window.__projectInput.clear()")
