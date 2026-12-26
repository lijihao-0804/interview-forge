"""Short-lived opaque source locators, never a GitHub credential or an AgentHub field."""

from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time
from dataclasses import dataclass, field

from interview_forge.ai.errors import AIServiceError
from interview_forge.services import github_app

_LOCK = threading.Lock()
_LIMIT = 512


@dataclass(frozen=True)
class _Source:
    login: str = field(repr=False)
    repo: str = field(repr=False)
    sha: str
    expires: float


_sources: dict[str, _Source] = {}


def identity(login: str) -> str:
    return hashlib.sha256(("github-source/" + login).encode()).hexdigest()


def _denied():
    return AIServiceError(
        "project_repository", "仓库授权或版本已变化，请重新选择。", status=403
    )


def issue(login: str, repo: str, sha: str) -> str:
    now = time.monotonic()
    with _LOCK:
        for key, row in tuple(_sources.items()):
            if row.expires <= now or row.login == login and row.repo == repo:
                del _sources[key]
        if len(_sources) >= _LIMIT:
            raise _denied()
        ref = secrets.token_hex(24)
        _sources[ref] = _Source(login, repo, sha, now + 900)
        return ref


def release(login: str, ref=None):
    with _LOCK:
        for key, row in tuple(_sources.items()):
            if row.login == login and (ref is None or key == ref):
                del _sources[key]


def local(login: str, ref: str) -> _Source:
    if not isinstance(ref, str) or not re.fullmatch("[0-9a-f]{48}", ref):
        raise _denied()
    with _LOCK:
        row = _sources.get(ref)
        if not row or row.login != login or row.expires <= time.monotonic():
            raise _denied()
        return row


def validate(login: str, ref: str):
    # Only check a pinned source. A browser cannot redirect this lookup.
    row = local(login, ref)
    try:
        github_app.check(identity(login), row.repo, row.sha)
    except ValueError:
        release(login, ref)
        raise _denied() from None
    if local(login, ref) is not row:
        raise _denied()
