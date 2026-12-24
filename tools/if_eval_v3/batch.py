"""Immutable inputs, crash-safe activation slots and private evidence for the operator."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import stat
import subprocess
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID


class Refused(Exception):
    """A fixed diagnostic code, never a request, URI, answer or browser exception."""


def require(ok, code):
    if not ok:
        raise Refused(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def protect_new(folder):
    """Apply only to a freshly created output path, never an existing shared tree."""
    if os.name == "nt":
        subprocess.run(
            [
                "pwsh.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(Path(__file__).with_name("private.ps1")),
                str(folder.resolve()),
            ],
            check=True,
        )


def private(folder):
    require(not folder.is_symlink() and folder.is_dir(), "directory")
    if os.name == "posix":
        st = folder.stat()
        require(st.st_uid == os.geteuid() and not stat.S_IMODE(st.st_mode) & 0o077, "permissions")


def persist(path, value):
    data = (
        value
        if isinstance(value, bytes)
        else json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    )
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return digest(data)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate_field")
    return result


def audio(path, checksum):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1_100_000, "wav_path")
    raw = path.read_bytes()
    require(digest(raw) == checksum, "wav_checksum")
    with wave.open(io.BytesIO(raw)) as w:
        require(
            (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getcomptype()) == (1, 2, 16000, "NONE"),
            "wav_format",
        )
        pcm = w.readframes(w.getnframes())
        require(3200 <= len(pcm) == w.getnframes() * 2 <= 800000, "wav_duration")
    return pcm


@dataclass(frozen=True, repr=False)
class Brief:
    role: str
    material: str
    style: str

    @classmethod
    def parse(cls, value):
        from interview_forge.ai.chat.voice_practice import interview

        require(
            isinstance(value, dict)
            and set(value) == {"role", "material", "style"}
            and value["style"] == "project",
            "brief",
        )
        event = {"type": "interview", "consent": True, **value}
        try:
            # Require the exact single-line form so the approved hash matches what the UI sends.
            validated = interview(event)
        except (TypeError, ValueError):
            raise Refused("brief") from None
        require(validated == event, "brief")
        return cls(**value)


@dataclass(frozen=True)
class Case:
    key: str
    width: int
    kind: str
    prompt: str = field(repr=False)
    pcm: bytes = field(repr=False)
    wav_sha256: str | None = None
    brief: Brief | None = field(default=None, repr=False)


def verify_brief(packet, brief, frames, evidence):
    """Only a matching, observed WS opt-in may attest to the material actually sent."""
    require(
        brief is not None
        and frames["ready"] == 1
        and not frames["up_bytes"]
        and not frames["commit"]
        and not evidence.get("brief_consent"),
        "scope",
    )
    require(
        set(packet) == {"type", "consent", "role", "material", "style"}
        and packet["type"] == "interview"
        and packet["consent"] is True,
        "scope",
    )
    observed = {key: packet[key] for key in ("role", "material", "style")}
    require(observed == vars(brief), "scope")
    raw = json.dumps(observed, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    evidence.update(brief_consent=True, brief_sha256=digest(raw))


# Operator-only round profile. Never take a channel or a count override from
# a case, the browser, or a site request. The original V3 defaults stay intact.
_V4_CHANNELS = {
    "text": ("text", 10),
    "ui": ("ui", 10),
    "project": ("voice", 8),
    "oral": ("voice", 6),
}


def read_plan(path: Path, checksum: str, *, round_channel: str | None = None):
    raw = path.read_bytes()
    require(not path.is_symlink() and digest(raw) == checksum, "manifest")
    spec = json.loads(raw.decode(), object_pairs_hook=unique)
    require(set(spec) == {"v", "run_key", "cases"} and type(spec["v"]) is int and spec["v"] == 3, "schema")
    require(re.fullmatch("[a-zA-Z0-9_-]{1,80}", spec["run_key"]), "run_key")
    cases = []
    keys = set()
    limits = {"text": 12, "ui": 8, "voice": 6}
    if round_channel is not None:
        require(type(round_channel) is str and round_channel in _V4_CHANNELS, "scope")
        wire_kind, cap = _V4_CHANNELS[round_channel]
        limits = {wire_kind: cap}
    require(type(spec["cases"]) is list and 0 < len(spec["cases"]) <= sum(limits.values()), "count")
    for i, row in enumerate(spec["cases"]):
        kind = row["kind"]
        require(kind in limits and limits[kind] > 0, "kind")
        limits[kind] -= 1
        key = row["case_key"]
        uid = UUID(key)
        require(uid.version == 4 and str(uid) == key and key not in keys, "case_key")
        keys.add(key)
        require(type(row["width"]) is int and row["width"] == (1280, 390)[i % 2], "width")
        fields = set(row) - {"case_key", "width", "kind"}
        if kind == "voice":
            if round_channel is not None:
                require(("brief" in fields) == (round_channel == "project"), "scope")
            require(
                fields in ({"wav", "sha256"}, {"wav", "sha256", "brief"})
                and re.fullmatch(r"[A-Za-z0-9_-]{1,100}\.wav", row["wav"]),
                "wav_name",
            )
            pcm = audio(path.parent / row["wav"], row["sha256"])
            brief = Brief.parse(row["brief"]) if "brief" in row else None
            cases.append(Case(key, row["width"], kind, "", pcm, row["sha256"], brief))
        else:
            require(
                fields == {"prompt"}
                and isinstance(row["prompt"], str)
                and 0 < len(row["prompt"]) <= 8000
                and row["prompt"].strip() == row["prompt"]
                and "\r" not in row["prompt"],
                "prompt",
            )
            cases.append(Case(key, row["width"], kind, row["prompt"], b""))
    return spec["run_key"], tuple(cases)


def run(folder: Path, manifest: Path, sha256: str, execute, *, approved_batch=None, round_channel=None):
    """The operator owns a single fixed spool across batches, outside the site.

    A case is burnt BEFORE login, including failures. Never resume an ambiguous
    batch, reuse an identity on partial failure, or serialize exception messages.
    """
    private(folder)
    require(round_channel is None or approved_batch is not None, "scope")
    if round_channel is None:
        # Once this spool is in controlled mode, omitting the channel must
        # not silently fall back to the legacy caps after a partial run.
        require(not any((folder / f"v4-{key}.reserved").exists() for key in _V4_CHANNELS), "scope")
    name, cases = read_plan(manifest, sha256, round_channel=round_channel)
    if approved_batch is not None:
        expected_name, kind, count = approved_batch
        require(
            type(count) is int and name == expected_name and len(cases) == count and all(c.kind == kind for c in cases),
            "scope",
        )
    if any((folder / (case.key + ".activation")).exists() for case in cases):
        raise FileExistsError("activation already used")
    if round_channel is not None:
        # Reserve the whole channel before the first login. A fresh run key
        # cannot buy another allocation after an interruption or budget stop.
        persist(folder / f"v4-{round_channel}.reserved", {"run_key": name, "sha256": sha256, "count": len(cases)})
    out = folder / ("batch-" + name)
    out.mkdir(mode=0o700)
    protect_new(out)
    persist(out / "manifest.sha256", sha256.encode())
    rows = []
    proofs = []
    subjects = {}
    for case in cases:
        persist(folder / (case.key + ".activation"), sha256.encode())
        dest = out / case.key
        dest.mkdir(mode=0o700)
        item = {"case_key": case.key, "kind": case.kind, "width": case.width, "status": "failed"}
        evidence = {"question": case.prompt, "answer": ""}
        if case.pcm:
            evidence["source_pcm_sha256"] = digest(case.pcm)
            evidence["wav_sha256"] = case.wav_sha256
        start = time.monotonic()
        try:
            execute(case, dest, evidence)
            item["status"] = "ok"
        except Refused as e:
            item["error"] = str(e)
        except Exception:  # noqa: BLE001 - do not serialize browser errors, credentials or private inputs
            item["error"] = "operator_error"
        item["elapsed_ms"] = round((time.monotonic() - start) * 1000)
        persist(dest / "evidence.json", dict(evidence, **item))
        item["files"] = {
            p.name: digest(p.read_bytes())
            for p in sorted(dest.iterdir())
            if p.is_file() and not p.is_symlink()
        }
        if "proof.json" in item["files"]:
            proof = json.loads((dest / "proof.json").read_text(encoding="utf8"))
            require(
                proof["case_key"] == case.key
                and set(proof)
                == {
                    "case_key",
                    "subject_id",
                    "conversation_id",
                    "voice_singleton" if case.kind == "voice" else "run_id",
                },
                "scope",
            )
            subject = subjects.setdefault(case.width, proof["subject_id"])
            require(
                subject == proof["subject_id"] and len(set(subjects.values())) == len(subjects), "isolation"
            )
            require(not any(p["conversation_id"] == proof["conversation_id"] for p in proofs), "duplicate")
            if "run_id" in proof:
                require(not any(p.get("run_id") == proof["run_id"] for p in proofs), "duplicate")
            proofs.append(proof)
        persist(dest / "receipt.json", item)
        rows.append(item)
        if item.get("error") in {"identity", "isolation", "scope", "duplicate", "revoke", "budget"}:
            break
    persist(out / "proof.json", proofs)
    persist(out / "index.json", rows)
    return rows
