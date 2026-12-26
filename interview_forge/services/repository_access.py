"""Short-lived opaque source locators, never a GitHub credential or an AgentHub field."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
import unicodedata
from dataclasses import dataclass, field

from interview_forge.ai.errors import AIServiceError
from interview_forge.services import github_app, github_history, github_runtime

_LOCK = threading.Lock()
_LIMIT = 512


@dataclass(frozen=True)
class _Source:
    login: str = field(repr=False)
    repo: str = field(repr=False)
    sha: str
    expires: float
    pin: github_history.Pin | None = field(default=None, repr=False)
    account: object = field(default=None, repr=False)
    snapshot: str = field(default="", repr=False)

    def scope_digest(self, owner: int, material: str) -> str:
        # A renewed local locator must not change the identity of the same approved facts.
        if not re.fullmatch("[a-f0-9]{64}", self.snapshot):
            raise _denied()
        record = {
            "material": hashlib.sha256(material.encode("utf-8")).hexdigest(),
            "owner": owner,
            "revision": self.snapshot,
        }
        canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(("if-project-scope-v1\n" + canonical).encode("utf-8")).hexdigest()


_sources: dict[str, _Source] = {}


def identity(login: str) -> str:
    return hashlib.sha256(("github-source/" + login).encode()).hexdigest()


def _denied():
    return AIServiceError(
        "project_repository", "仓库授权或版本已变化，请重新选择。", status=403
    )


def issue(login: str, repo: str, sha: str, pin: github_history.Pin | None = None, *,
          account=None, snapshot: str = "") -> str:
    if pin and pin.snapshot:
        if snapshot and snapshot != pin.snapshot:
            raise _denied()
        snapshot = pin.snapshot
    if not re.fullmatch("[a-f0-9]{64}", snapshot):
        raise _denied()
    now = time.monotonic()
    if account:
        account.check()
    with _LOCK, github_runtime.records(login, _sources):
        for key, row in tuple(_sources.items()):
            if row.expires <= now or row.login == login and row.repo == repo:
                del _sources[key]
        if len(_sources) >= _LIMIT:
            raise _denied()
        ref = secrets.token_hex(24)
        _sources[ref] = _Source(login, repo, sha, now + 900, pin, account, snapshot)
        return ref


def release(login: str, ref=None):
    with _LOCK, github_runtime.records(login, _sources):
        for key, row in tuple(_sources.items()):
            if row.login == login and (ref is None or key == ref):
                del _sources[key]


def local(login: str, ref: str, *, gate=None) -> _Source:
    if not isinstance(ref, str) or not re.fullmatch("[0-9a-f]{48}", ref):
        raise _denied()
    with _LOCK, github_runtime.records(login, _sources):
        row = _sources.get(ref)
        if not row or row.login != login or row.expires <= time.monotonic():
            raise _denied()
    if row.account:
        try:
            row.account.check(gate)
        except ValueError:
            release(login, ref)
            raise _denied() from None
    return row


def guard_summary(login: str, ref: str, text: str):
    """Check the full approved brief, including facts edited in other source cards."""
    row = local(login, ref)
    scan = unicodedata.normalize("NFKC", text).casefold()
    if (row.repo.casefold() in scan or ref in scan or row.sha[:9] in scan
            or (row.pin and row.pin.commit and row.pin.commit[:9] in scan)
            or re.search(r"[a-f0-9]{40}|(?:pr|pull request)\s*#?\d+|#\d+|github\.com", scan)):
        raise ValueError("请从摘要中去掉仓库地址、提交号或 PR 编号。")


def validate(login: str, ref: str) -> _Source:
    # Only check a pinned source. A browser cannot redirect this lookup.
    row = local(login, ref)
    try:
        if row.pin:
            snapshot = github_history.check(identity(login), row.repo, row.sha, row.pin)
        else:
            snapshot = github_app.check(identity(login), row.repo, row.sha)
        if not row.snapshot or row.snapshot != snapshot:
            raise ValueError
    except ValueError:
        release(login, ref)
        raise _denied() from None
    if local(login, ref) != row:
        raise _denied()
    return row
