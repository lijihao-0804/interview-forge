"""Last boundary between an authenticated Coach Run and the site's transcript."""
import json
import re
import unicodedata


_INVISIBLE = re.compile(r"[\s\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f"
                        r"\u202a-\u202e\u2060-\u206f\u2800\u3164\ufe00-\ufe0f\ufeff\uffa0\U000e0100-\U000e01ef]")
_OPENERS = ("[[ui:", "[[ui=", "[[ui{", "[[ui]", "[[view:", "[[view=", "[[view]",
            "<think", "</think", "<analysis", "</analysis", "<reasoning", "</reasoning", "<|")
_PARTIAL = tuple({s[:n] for s in _OPENERS for n in range(1, len(s))})
_FOLD = str.maketrans("【】", "[]")
_HEADER = re.compile(r"[\s\ufeff\u200b\u2060]*\[\[(?:ui|view):", re.IGNORECASE)
_END = re.compile(r"\]\](?:[^\S\r\n]*(?:\r?\n|\\r\\n|\\n(?![a-zA-Z])))?")
_EMPTY_BREAKS = re.compile(r"(?:\\r\\n|\\n)+")
_SIMPLE = re.compile(r'[a-z0-9_]+|\{[^{}\[\]"\r\n]*\}', re.IGNORECASE)
_CONTROL_LINE = re.compile(r"[^\r\n]*\]\][ \t]*(?:\r?\n|\Z)")
_THOUGHT = re.compile(
    r"[\s\ufeff\u200b]*<(?P<name>think|analysis|reasoning)>.*?</(?P=name)>(?:\r?\n)?",
    re.IGNORECASE | re.DOTALL,
)


def _probe(text: str) -> str:
    # Normalize only for detection. Never fold the actual answer or its indentation.
    folded = unicodedata.normalize("NFKC", text).translate(_FOLD).lower()
    return _INVISIBLE.sub("", folded)


def has_body(text: str, *, markdown: bool = True) -> bool:
    return any((not markdown or ch not in "#>*_~`|") and unicodedata.category(ch) not in {"Cc", "Cf", "Cs"}
               for ch in _INVISIBLE.sub("", text))


def _header_end(raw: str, pos: int) -> int | None:
    # A same-line answer can itself contain arrays ending in }]]. Find the
    # protocol object's boundary without interpreting it as an authorized view.
    if raw.startswith("{", pos):
        try:
            _, end = json.JSONDecoder().raw_decode(raw, pos)
        except (ValueError, RecursionError):
            pass
        else:
            close = _END.match(raw, end)
            return close.end() if close and "\n" not in raw[pos:end] and "\r" not in raw[pos:end] else None
    simple = _SIMPLE.match(raw, pos)
    if simple and (close := _END.match(raw, simple.end())):
        return close.end()
    # A malformed standalone control line is discardable. Never guess where
    # untrusted metadata ends in a malformed inline object.
    line = _CONTROL_LINE.match(raw, pos)
    return line.end() if line else None


def public_answer(raw: object) -> str | None:
    """Only a complete, unmistakably delimited preamble may be removed."""
    if not isinstance(raw, str) or re.search(r"[\ud800-\udfff]", raw):
        return None
    start = 0
    while True:
        if header := _HEADER.match(raw, start):
            end = _header_end(raw, header.end())
            if end is None:
                return None
            start = end
        elif thought := _THOUGHT.match(raw, start):
            start = thought.end()
        else:
            break
    text = raw[start:]
    # A transport may leave a literal escaped line separator after the
    # control line. Never unescape code, paths or ordinary answer text.
    if start and _EMPTY_BREAKS.fullmatch(_INVISIBLE.sub("", text)):
        return None
    probe = _probe(text)
    if (not has_body(text) or probe in {"[[ui", "[[view"}
            or any(opener in probe for opener in _OPENERS)):
        return None
    return text


class PublicDeltas:
    """Hold split prefixes. On protocol residue defer to the final GET, never parse a view."""

    def __init__(self):
        self.pending = ""
        self.final_only = False

    def feed(self, payload: dict) -> str:
        if self.final_only:
            return ""
        if (set(payload) != {"delta"} or not isinstance(payload["delta"], str)
                or re.search(r"[\ud800-\udfff]", payload["delta"])):
            self.final_only = True
            return ""
        text = self.pending + payload["delta"]
        self.pending = ""
        probe = _probe(text)
        if any(opener in probe for opener in _OPENERS):
            self.final_only = True
            return ""
        if probe.endswith(_PARTIAL):
            if len(text) > 512:
                self.final_only = True
            else:
                self.pending = text
            return ""
        return text
