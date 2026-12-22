"""Create exactly two synthetic Chinese utterances locally. Windows with HuiHui only."""

import wave

import win32com.client as com

from deploy import OUT

SCRIPTS = {
    "detail": "请详细介绍一下二叉树的层序遍历。",
    "barge": "等一下，请换一个问题。",
}


def main():
    folder = OUT / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    speaker = com.Dispatch("SAPI.SpVoice")
    token = next((v for v in speaker.GetVoices() if "huihui" in v.Id.lower()), None)
    if token is None:
        token = com.Dispatch("SAPI.SpObjectToken")
        token.SetId(
            r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices\Tokens\TTS_MS_ZH-CN_HUIHUI_11.0",
            None,
            False,
        )
    speaker.Voice = token
    speaker.Rate = 1
    for name, text in SCRIPTS.items():
        path = folder / (name + ".wav")
        if path.exists():
            raise FileExistsError(path)
        stream = com.Dispatch("SAPI.SpFileStream")
        stream.Format.Type = 18
        stream.Open(str(path), 3, False)
        try:
            speaker.AudioOutputStream = stream
            speaker.Speak(text, 0)
        finally:
            stream.Close()
        with wave.open(str(path)) as f:
            if (f.getframerate(), f.getsampwidth(), f.getnchannels()) != (16000, 2, 1):
                raise ValueError("unexpected WAV")


if __name__ == "__main__":
    main()
