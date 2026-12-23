"""Last boundary between an authenticated Coach Run and the site's transcript."""
import re
import unicodedata


_INVISIBLE = re.compile(r"[\s\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f"
                        r"\u202a-\u202e\u2060-\u206f\u2800\u3164\ufe00-\ufe0f\ufeff\uffa0\U000e0100-\U000e01ef]")
_OPENERS = ("[[ui:", "[[ui=", "[[ui{", "[[ui]", "[[view:", "[[view=", "[[view]",
            "<think", "</think", "<analysis", "</analysis", "<reasoning", "</reasoning", "<|")
_PARTIAL = tuple({s[:n] for s in _OPENERS for n in range(1, len(s))})
_FOLD = str.maketrans("【】", "[]")
_HEADER = re.compile(
    r"[\s\ufeff\u200b\u2060]*\[\[(?:ui|view):"
    r"(?:[a-z0-9_]+\]\]|\{[^\r\n]*\}\]\]|[^\r\n]*\]\](?=[ \t]*(?:\r?\n|\Z)))"
    r"(?:[ \t]*\r?\n)?", re.IGNORECASE,
)
_THOUGHT = re.compile(
    r"[\s\ufeff\u200b]*<(?P<name>think|analysis|reasoning)>.*?</(?P=name)>(?:\r?\n)?",
    re.IGNORECASE | re.DOTALL,
)


def _probe(text: str) -> str:
    # Normalize only for detection. Never fold the actual answer or its indentation.
    folded = unicodedata.normalize("NFKC", text).translate(_FOLD).lower()
    return _INVISIBLE.sub("", folded)


def has_body(text: str) -> bool:
    return any(ch not in "#>*_~`|" and unicodedata.category(ch) not in {"Cc", "Cf", "Cs"}
               for ch in _INVISIBLE.sub("", text))


def public_answer(raw: object) -> str | None:
    """Only a complete, unmistakably delimited preamble may be removed."""
    if not isinstance(raw, str) or re.search(r"[\ud800-\udfff]", raw):
        return None
    start = 0
    while marker := _HEADER.match(raw, start) or _THOUGHT.match(raw, start):
        start = marker.end()
    text = raw[start:]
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
