"""GitHub App authorization. Each browser grant is short lived, even with an account link."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from urllib.parse import urlencode, urlsplit

import httpx
from httpx import TimeoutException

from interview_forge.services import github_connections as links
from interview_forge.services import github_runtime
from interview_forge.services import project_github as source

CALLBACK_PATH = "/api/chat/github/callback"
OAUTH_ISSUER = "https://github.com/login/oauth"
_AUTHORIZE = OAUTH_ISSUER + "/authorize"
_EXCHANGE = OAUTH_ISSUER + "/access_token"
_API = "https://api.github.com"
_LOGIN = "GitHub 授权已失效，请重新授权。"
_DENIED = "无法核实所选仓库的只读授权，请检查安装权限和版本。"
_FAILED = "GitHub 授权或读取失败，请重新核对。"
_PENDING_TTL = 300
_SESSION_TTL = 900
_CAPACITY = 128
_MAX_CALLS = 32
_MAX_RESULTS = 300
_PERMISSIONS = {"contents": "read", "metadata": "read"}
_WITH_PULLS = {**_PERMISSIONS, "pull_requests": "read"}


@dataclass(frozen=True, repr=False)
class _Config:
    app_id: int
    client_id: str
    secret: str
    redirect: str

    @property
    def binding(self) -> bytes:
        return hashlib.sha256(f"{self.app_id}\0{self.client_id}\0{self.redirect}\0{self.secret}".encode()).digest()


def _config() -> _Config:
    app_id = os.getenv("IF_GITHUB_APP_ID", "")
    client = os.getenv("IF_GITHUB_APP_CLIENT_ID", "")
    secret = os.getenv("IF_GITHUB_APP_CLIENT_SECRET", "")
    redirect = os.getenv("IF_GITHUB_APP_REDIRECT_URI", "")
    if (not re.fullmatch(r"[1-9][0-9]{0,15}", app_id)
            or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", client)
            or not re.fullmatch(r"[!-~]{1,256}", secret) or secret == client
            or not re.fullmatch(r"https?://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?" + CALLBACK_PATH, redirect)):
        raise ValueError(_LOGIN)
    try:
        url = urlsplit(redirect)
        if (not url.hostname or url.port == 0 or ".." in url.hostname
                or (url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"))):
            raise ValueError
    except ValueError:
        raise ValueError(_LOGIN) from None
    return _Config(int(app_id), client, secret, redirect)


def enabled() -> bool:
    try:
        _config()
    except ValueError:
        return False
    return True


@dataclass(repr=False, eq=False)
class _Session:
    binding: bytes
    expires: float
    state: str
    verifier: str
    token: str = ""
    choices: dict = field(default_factory=dict)
    grant: str = field(default_factory=lambda: secrets.token_hex(24))
    link: links.Link | None = None
    include_all: bool = False


_lock = threading.Lock()
_sessions: dict[str, _Session] = {}
_timer: threading.Timer | None = None


def _scope(scope):
    if not isinstance(scope, str) or not re.fullmatch(r"[0-9a-f]{64}", scope):
        raise ValueError(_LOGIN)


@contextmanager
def _locked(scope):
    _scope(scope)
    with _lock, github_runtime.records(scope, _sessions, session=True):
        yield


def _forget(scope):
    old = _sessions.pop(scope, None)
    if old is not None:
        old.state = old.verifier = old.token = ""
        old.choices.clear()


def _prune():
    now = time.monotonic()
    for scope in [key for key, entry in _sessions.items() if entry.expires <= now]:
        _forget(scope)


def _schedule():
    # One process-local cleanup timer, no tokens in callbacks or thread arguments.
    global _timer
    if _timer is None and _sessions and not github_runtime.active():
        _timer = threading.Timer(30, _sweep)
        _timer.daemon = True
        _timer.start()


def _sweep():
    global _timer
    with _lock:
        _timer = None
        _prune()
        _schedule()


def _current(scope, expected=None):
    """Called under the lock. A fresh grant ID also invalidates in-flight operations."""
    session = _sessions.get(scope)
    if session is None or (expected is not None and session.grant != expected.grant):
        raise ValueError(_LOGIN)
    try:
        config = _config()
        if session.expires <= time.monotonic() or session.binding != config.binding:
            raise ValueError(_LOGIN)
    except ValueError:
        _forget(scope)
        raise
    return session, config


def disconnect(scope: str) -> None:
    """Forget this website grant and any pending callback, without changing the installation."""
    _scope(scope)
    with _locked(scope):
        _forget(scope)


def status(scope: str) -> dict:
    """No network calls or private repository names before a user opens the picker."""
    slug = os.getenv("IF_GITHUB_APP_SLUG", "")
    result = {"authorized": False}
    if re.fullmatch("[a-z0-9][a-z0-9-]{0,99}", slug):
        result["slug"] = slug
    with _locked(scope):
        try:
            session, _ = _current(scope)
            result["authorized"] = bool(session.token)
        except ValueError:
            pass
    return result


def begin(scope: str, *, login=None, include_all=False) -> str:
    _scope(scope)
    with _locked(scope):
        _forget(scope)
        config = _config()
        _prune()
        if len(_sessions) >= _CAPACITY:
            raise ValueError("授权请求较多，请稍后再试。")
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        entry = _Session(config.binding, time.monotonic() + _PENDING_TTL, state, verifier,
                         include_all=include_all)
        _sessions[scope] = entry
        _schedule()
    if login is not None:
        link = links.start(login, config.binding)
        with _locked(scope):
            current, _ = _current(scope, entry)
            current.link = link
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return _AUTHORIZE + "?" + urlencode({
        "client_id": config.client_id, "redirect_uri": config.redirect, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256", "allow_signup": "false",
    })


def _client() -> httpx.Client:
    return httpx.Client(
        trust_env=False, follow_redirects=False, timeout=httpx.Timeout(4, connect=2),
        headers={"Accept-Encoding": "identity", "User-Agent": "InterviewForge-SelectedSource",
                 "Cache-Control": "no-store"},
    )


class ReadTimedOut(ValueError):
    """Bounded transport failure, without details of the requested URL."""


@contextmanager
def _transport():
    try:
        with _client() as client:
            yield client
    except source.BlockedFile:
        raise
    except TimeoutException:
        raise ReadTimedOut(_FAILED) from None
    except (httpx.HTTPError, httpx.InvalidURL, OSError, UnicodeError, ValueError):
        raise ValueError(_FAILED) from None


def _tokens(config, data):
    started = time.monotonic()
    with _transport() as client, client.stream(
        "POST", _EXCHANGE, headers={"Accept": "application/json"},
        data={"client_id": config.client_id, "client_secret": config.secret, **data},
    ) as response:
        payload = source._payload(response, 16 * 1024, started + 8)
    token, ttl = payload.get("access_token"), payload.get("expires_in")
    if ("error" in payload or payload.get("scope", "") != "" or payload.get("token_type") not in ("bearer", "Bearer")
            or not isinstance(token, str) or not re.fullmatch(r"ghu_[a-zA-Z0-9_-]{16,512}", token)
            or type(ttl) is not int or not 30 < ttl <= 8 * 3600):
        raise ValueError(_LOGIN)
    return payload


def _exchange(config, verifier, code, *, remember=False):
    if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z0-9_.~-]{1,512}", code):
        raise ValueError(_LOGIN)
    started = time.monotonic()
    now = int(time.time())
    result = _tokens(config, {"redirect_uri": config.redirect, "code": code, "code_verifier": verifier})
    if remember:
        return _pair(result, now)
    token, ttl = result["access_token"], result["expires_in"]
    return token, started + min(_SESSION_TTL, ttl - 30)


def _pair(payload, now, previous=None):
    secret, ttl = payload.get("refresh_token"), payload.get("refresh_token_expires_in")
    if (not isinstance(secret, str) or not re.fullmatch(r"ghr_[a-zA-Z0-9_-]{16,512}", secret)
            or type(ttl) is not int or not 90 < ttl <= 15897600
            or previous and (secret == previous["refresh"] or payload["access_token"] == previous["access"])):
        raise ValueError(_LOGIN)
    started = time.monotonic()
    with _transport() as client, client.stream(
        "GET", _API + "/user", headers={"Authorization": "Bearer " + payload["access_token"],
                                        "Accept": "application/vnd.github+json"},
    ) as response:
        identity = source._payload(response, 128 * 1024, started + 8).get("id")
    if type(identity) is not int or identity <= 0 or previous and identity != previous["account"]:
        raise ValueError(_LOGIN)
    return {"account": identity, "access": payload["access_token"], "refresh": secret,
            "until": now + payload["expires_in"], "renew_until": now + ttl,
            "include_all": previous["include_all"] if previous else False}


def _renew(config, previous):
    now = int(time.time())
    result = _tokens(config, {"grant_type": "refresh_token", "refresh_token": previous["refresh"]})
    return _pair(result, now, previous)


def _install(session, pair):
    left = min(_SESSION_TTL, pair["until"] - time.time() - 30)
    if left <= 0:
        raise ValueError(_LOGIN)
    session.token, session.include_all = pair["access"], pair["include_all"]
    session.expires = time.monotonic() + left


def complete(scope: str, state: str, code: str) -> None:
    _scope(scope)
    with _locked(scope):
        session, config = _current(scope)
        if (not session.state or not isinstance(state, str) or not state.isascii()
                or not hmac.compare_digest(session.state, state)):
            raise ValueError(_LOGIN)
        verifier = session.verifier
        session.state = session.verifier = ""  # atomically consume, including failed exchanges
    try:
        if session.link:
            pair = _exchange(config, verifier, code, remember=True)
            pair["include_all"] = session.include_all
            session.link.save(pair)
            with _locked(scope):
                current, _ = _current(scope, session)
                _install(current, pair)
            return
        token, expires = _exchange(config, verifier, code)
        with _locked(scope):
            current, _ = _current(scope, session)
            if expires <= time.monotonic():
                raise ValueError(_LOGIN)
            current.token, current.expires = token, expires
    except Exception:
        if session.link:
            session.link.forget()
        with _locked(scope):
            if scope in _sessions and _sessions[scope].grant == session.grant:
                _forget(scope)
        raise


def connection_status(scope, login):
    result = status(scope)
    result["can_remember"] = links.enabled()
    linked = links.find(login, _config().binding) if result["can_remember"] else None
    with _locked(scope):
        local = _sessions.get(scope)
        if local and local.token and local.link and local.link != linked:
            _forget(scope)
            result["authorized"] = False
    result["remembered"] = linked is not None
    if linked:
        result["connection"] = hmac.digest(scope.encode(), linked.generation.encode(), "sha256").hex()
    result["authorized"] |= result["remembered"]
    return result


def account_link(scope):
    with _locked(scope):
        session = _sessions.get(scope)
        return session.link if session and session.token else None


def resume(scope, login):
    """Hydrate an opted-in account only on a deliberate picker operation."""
    if not links.enabled():
        return
    _scope(scope)
    with _locked(scope):
        _prune()
        if scope in _sessions:
            return
        config = _config()
    link = links.find(login, config.binding)
    if not link:
        return
    pair = link.load(lambda old: _renew(config, old))
    entry = _Session(config.binding, 0, "", "", link=link)
    _install(entry, pair)
    link.check()
    with _locked(scope):
        if scope in _sessions or len(_sessions) >= _CAPACITY:
            raise ValueError(_LOGIN)
        _sessions[scope] = entry
        _schedule()


class _APIClient:
    def __init__(self, scope, client):
        _scope(scope)
        with _locked(scope):
            self.session, config = _current(scope)
            if not self.session.token:
                raise ValueError(_LOGIN)
        self.app_id = config.app_id
        self.scope = scope
        self.client = client
        self.left = _MAX_CALLS
        self.deadline = time.monotonic() + 25

    def guard(self):
        if self.session.link:
            self.session.link.check()
        with _locked(self.scope):
            _current(self.scope, self.session)
            if self.deadline <= time.monotonic():
                raise ValueError(_FAILED)
            return self.session.token

    def get(self, path, limit=128 * 1024, *, array=False):
        token = self.guard()
        self.left -= 1
        if self.left < 0:
            raise ValueError(_FAILED)
        self.client.cookies.clear()
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError(_FAILED)
        tree = bool(re.search(r"/git/trees/[a-f0-9]{40}\?recursive=1\Z", path))
        with self.client.stream(
            "GET", _API + path, timeout=httpx.Timeout(min(4, remaining), connect=min(2, remaining)),
            headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                     "Accept-Encoding": "gzip" if tree else "identity"},
        ) as response:
            if response.status_code in (401, 403):
                with _locked(self.scope):
                    if self.scope in _sessions and _sessions[self.scope].grant == self.session.grant:
                        _forget(self.scope)
                if self.session.link and response.status_code == 401:
                    self.session.link.rejected(token)
                raise ValueError(_LOGIN)
            data = source._payload(response, limit, self.deadline, array=array, allow_gzip=tree)
        self.guard()
        return data


@contextmanager
def _api(scope):
    with _transport() as client:
        api = _APIClient(scope, client)
        yield api
        api.guard()


def _pages(api, path, key, selection="selected"):
    """Use our own page URLs. Never follow Link or repository URLs from responses."""
    total = None
    seen = set()
    for page in range(1, _MAX_RESULTS // 100 + 1):
        data = api.get(f"{path}?per_page=100&page={page}", 2 * 1024 * 1024)
        count, items = data.get("total_count"), data.get(key)
        if (type(count) is not int or not 0 <= count <= _MAX_RESULTS
                or (total is not None and total != count) or not isinstance(items, list)
                or len(items) != min(100, count - len(seen))
                or (key == "repositories" and data.get("repository_selection", selection) != selection)):
            raise ValueError(_DENIED)
        total = count
        for item in items:
            if not isinstance(item, dict) or type(item.get("id")) is not int or item["id"] <= 0 or item["id"] in seen:
                raise ValueError(_DENIED)
            seen.add(item["id"])
            yield item
        if len(seen) == total:
            return
    raise ValueError(_DENIED)


@dataclass(frozen=True)
class _Repository:
    installation: int
    identifier: int
    name: str
    pulls: bool = False
    language: str = "unknown"
    size: int | None = None
    pushed: str | None = None
    selection: str = "selected"


def _allowed(api, target=None):
    allowed = {}
    for app in _pages(api, "/user/installations", "installations"):
        selection = app.get("repository_selection")
        if (type(app.get("app_id")) is not int or app["app_id"] != api.app_id
                or not (selection == "selected" or selection == "all" and api.session.include_all)
                or app.get("suspended_at") is not None
                or app.get("permissions") not in (_PERMISSIONS, _WITH_PULLS)):
            continue
        account = app.get("account")
        login = account.get("login") if isinstance(account, dict) else None
        if not isinstance(login, str) or not login:
            raise ValueError(_DENIED)
        if target and target.split("/", 1)[0].lower() != login.lower():
            continue
        path = f"/user/installations/{app['id']}/repositories"
        for item in _pages(api, path, "repositories", selection):
            name, permissions = item.get("full_name"), item.get("permissions")
            if (source._repository(name) != name or name.split("/", 1)[0].lower() != login.lower()
                    or name.lower() in allowed):
                raise ValueError(_DENIED)
            # Repository permissions describe the user's own role. The App's grant
            # above must still be exactly read-only, even for a repository owner.
            if item.get("disabled") or (permissions is not None and (
                    not isinstance(permissions, dict) or permissions.get("pull") is not True)):
                continue
            allowed[name.lower()] = _Repository(
                app["id"], item["id"], name, app["permissions"] == _WITH_PULLS,
                item.get("language"), item.get("size"), item.get("pushed_at"), selection,
            )
            if len(allowed) > _MAX_RESULTS:
                raise ValueError(_DENIED)
    return allowed


def repositories(scope: str) -> list[str]:
    with _api(scope) as api:
        allowed = _allowed(api)
        # Even repository names can be private. A changed installation or a
        # disappearing repository during pagination invalidates the whole list.
        if allowed and _allowed(api) != allowed:
            raise ValueError(_DENIED)
        return sorted((item.name for item in allowed.values()), key=str.lower)


def _resolve(api, repo):
    selected = _allowed(api, repo).get(repo.lower())
    if selected is None:
        raise ValueError(_DENIED)

    def get(suffix, limit=128 * 1024, *, array=False):
        return api.get(f"/repos/{selected.name}{suffix}", limit, array=array)

    metadata = get("")
    if (type(metadata.get("id")) is not int or metadata["id"] != selected.identifier
            or metadata.get("full_name") != selected.name or metadata.get("disabled")
            or type(metadata.get("private")) is not bool
            or metadata.get("visibility") != ("private" if metadata["private"] else "public")):
        raise ValueError(_DENIED)
    sha, tree = source._branch(get, metadata.get("default_branch"))
    return selected, sha, tree, get


@contextmanager
def _verify_blocked_selection(api, selected, sha, tree):
    # A blocked excerpt skips the normal final check. Only let the browser
    # keep the directory if the same grant, repository and revision still hold.
    try:
        yield
    except source.BlockedFile:
        if _resolve(api, selected.name)[:3] != (selected, sha, tree):
            raise ValueError(_DENIED) from None
        api.guard()
        raise


@contextmanager
def _snapshot(scope, repo, expected=None, *, choice=None):
    with _api(scope) as api:
        repo = source._repository(repo)
        if choice and (api.session.grant != choice[0].grant or time.time() >= choice[2]):
            raise ValueError(_DENIED)
        selected, sha, tree, get = _resolve(api, repo)
        if choice and (selected != choice[1] or time.time() >= choice[2]):
            raise ValueError(_DENIED)
        if expected is not None and sha != expected:
            raise ValueError(_DENIED)
        truncated, files = source._tree(get, tree)
        with _verify_blocked_selection(api, selected, sha, tree):
            yield selected, sha, tree, get, truncated, files
        if _resolve(api, repo)[:3] != (selected, sha, tree):
            raise ValueError(_DENIED)
        if choice and time.time() >= choice[2]:
            raise ValueError(_DENIED)


def catalog(scope: str, repo: str, *, expected=None) -> dict:
    from interview_forge.services import github_mcp
    with _snapshot(scope, repo, choice=expected) as (selected, sha, _, _, truncated, files):
        activity = ["commit", "pull"] if selected.pulls else ["commit"]
        return {"repo": selected.name, "sha": sha, "truncated": truncated,
                **({"history": activity} if github_mcp.enabled() else {}),
                "files": [{"path": f.path, "kind": f.kind, "size": f.size, "blob": f.blob} for f in files]}


def revision_digest(repository: _Repository, sha: str, tree: str) -> str:
    """Bind the checked installation and immutable repository ID, never a mutable name."""
    record = f"github-revision-v1\n{repository.installation}\n{repository.identifier}\n{sha}\n{tree}"
    return hashlib.sha256(record.encode("ascii")).hexdigest()


def read_bound(scope: str, repo: str, sha: str, paths: list[str]) -> tuple[dict, str]:
    selected = source._selection(paths)
    with _snapshot(scope, repo, source._sha(sha)) as (repository, revision, tree, get, _, files):
        result = {"repo": repository.name, "sha": revision, "sources": source._sources(get, files, selected)}
        return result, revision_digest(repository, revision, tree)


def read(scope: str, repo: str, sha: str, paths: list[str]) -> dict:
    return read_bound(scope, repo, sha, paths)[0]


def check(scope: str, repo: str, sha: str) -> str:
    expected = source._sha(sha)
    with _api(scope) as api:
        selected, revision, tree, _ = _resolve(api, source._repository(repo))
        if revision != expected:
            raise ValueError(_DENIED)
        return revision_digest(selected, revision, tree)
