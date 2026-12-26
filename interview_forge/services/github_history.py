"""Read-only GitHub history. A browser can select only entries actually listed to its login."""
from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass, replace

from interview_forge.services import github_app as app
from interview_forge.services import github_mcp
from interview_forge.services import project_github as source

_MAX_PAGE = 5
_PAGE_SIZE = 10
_MAX_KEYS = 100
_MAX_BODY = 1024 * 1024
_HIDDEN = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]|"
    r"[\w.+-]+@[\w.-]+|(?:^|\s)@[\w-]+|(?:https?|ssh)://|"
    r"(?:co-authored-by|signed-off-by|reviewed-by|authorization|system|assistant|developer)\s*[:：]|"
    r"忽略.{0,12}(?:指令|提示词)|ignore (?:all )?(?:prior|previous)", re.IGNORECASE,
)


@dataclass(frozen=True, repr=False)
class _Choice:
    repo: app._Repository
    revision: str
    kind: str
    number: str
    title: str


@dataclass(frozen=True, repr=False)
class Pin:
    repo: app._Repository
    number: str = ""
    stamp: bytes = b""
    commit: str = ""
    grant: str | None = None
    snapshot: str = ""


def _safe(text, limit):
    if not isinstance(text, str):
        return ""
    text = text.replace("\r\n", "\n").strip()
    if not text or len(text) > limit or source._sensitive(text) or _HIDDEN.search(text):
        return ""
    return text


def _subject(text):
    value = text.split("\n", 1)[0] if isinstance(text, str) else None
    return _safe(value, 180) or "标题已省略，请核对变更"


def _evidence_scope(repo):
    # Discovery signals can change after a push to an unrelated branch or a
    # delayed GitHub statistics refresh. Never treat them as grant identity.
    # Retain the installation, repository ID/name, selection and permissions.
    return replace(repo, language="unknown", size=None, pushed=None)


def _entry(row, repo, sha, kind):
    if type(row) is not dict:
        raise ValueError
    if kind == "commit":
        key = source._sha(row.get("sha"))
        info = row.get("commit")
        if not isinstance(info, dict):
            raise ValueError
        title = _subject(info.get("message"))
        url = f"https://github.com/{repo.name}/commit/{key}"
    else:
        number = row.get("number")
        if type(number) is not int or not 1 <= number <= 2**31-1:
            raise ValueError
        key, title = str(number), _subject(row.get("title"))
        url = f"https://github.com/{repo.name}/pull/{key}"
    if row.get("html_url") != url:
        raise ValueError
    return _Choice(_evidence_scope(repo), sha, kind, key, title)


def history(scope, name, sha, kind, page):
    if kind not in ("commit", "pull") or type(page) is not int or not 1 <= page <= _MAX_PAGE:
        raise ValueError
    name, sha = source._repository(name), source._sha(sha)
    with app._api(scope) as api:
        repo, revision, tree, _ = app._resolve(api, name)
        if sha != revision or (kind == "pull" and not repo.pulls):
            raise ValueError
        owner, project = repo.name.split("/")
        args = {"owner": owner, "repo": project, "page": page, "perPage": _PAGE_SIZE}
        if kind == "commit":
            tool = "list_commits"
            args.update(sha=sha)
        else:
            tool = "list_pull_requests"
            args.update(state="all", sort="updated", direction="desc")
        result = github_mcp.call(api.guard(), tool, args)
        api.guard()
        if isinstance(result, dict):
            result = result.get("items")
        if not isinstance(result, list) or len(result) > _PAGE_SIZE:
            raise ValueError
        rows = [_entry(row, repo, sha, kind) for row in result]
        if len({r.number for r in rows}) != len(rows):
            raise ValueError
        if app._resolve(api, name)[:3] != (repo, revision, tree):
            raise ValueError
        entries = []
        with app._locked(scope):
            grant, _ = app._current(scope, api.session)
            for row in rows:
                key = secrets.token_hex(20)
                if len(grant.choices) >= _MAX_KEYS:
                    del grant.choices[next(iter(grant.choices))]
                grant.choices[key] = row
                entries.append({"key": key, "title": row.title, "number": row.number})
        return {"entries": entries, "more": len(rows) == _PAGE_SIZE and page < _MAX_PAGE}


def _pull(repo, number, get):
    if not repo.pulls:
        raise ValueError
    pr = get(f"/pulls/{number}", _MAX_BODY)
    if (pr.get("number") != int(number) or type(pr.get("number")) is not int
            or pr.get("html_url") != f"https://github.com/{repo.name}/pull/{number}"
            or pr.get("state") not in ("open", "closed") or type(pr.get("merged")) is not bool):
        raise ValueError
    try:
        if pr["base"]["repo"]["id"] != repo.identifier or pr["base"]["repo"]["full_name"] != repo.name:
            raise ValueError
        base, head = source._sha(pr["base"]["sha"]), source._sha(pr["head"]["sha"])
    except (KeyError, TypeError):
        raise ValueError from None
    status = "已合并" if pr["merged"] else ("未合并" if pr["state"] == "open" else "已关闭，未合并")
    snapshot = (base, head, status, pr.get("updated_at"), pr.get("title"), pr.get("body"))
    pin = Pin(repo, number, hashlib.sha256(repr(snapshot).encode("utf-8")).digest())
    return pin, status, pr


def _patches(files, excerpts):
    """Show small, complete diff lines only. Omitted patches are never treated as proof."""
    if not isinstance(files, list) or len(files) > 12 or any(not isinstance(f, dict) for f in files):
        raise ValueError
    lines = []
    matches = []
    for item in files:
        path, patch = item.get("filename"), item.get("patch")
        if not source._kind(path) or source._sensitive(path) or not _safe(patch, 32000):
            continue
        diff = [s for s in patch.splitlines() if s.startswith(("+", "-", "@@"))]
        if not diff:
            continue
        lines.append(path)
        for line in diff:
            if len(line) > 240 or len(lines) >= 38 or sum(map(len, lines)) + len(line) > 1850:
                return "\n".join(lines + ["…"]), matches
            lines.append(line)
            # Only compare additions actually shown in this picker. This
            # establishes textual overlap, not authorship or deployment.
            if (line.startswith("+") and len(line[1:].strip()) >= 8 and path not in matches
                    and line[1:] in excerpts.get(path, ())):
                matches.append(path)
    return "\n".join(lines), matches


def _inspect(choice, get, excerpts, *, explain=None):
    repo, key = choice.repo, choice.number
    if choice.kind == "commit":
        item = get(f"/commits/{key}?per_page=12", _MAX_BODY)
        if _entry(item, repo, choice.revision, "commit") != choice:
            raise ValueError
        subject = choice.title
        patches, matches = _patches(item.get("files", []), excerpts)
        pin, status = Pin(repo), "此版本的提交历史"
    else:
        pin, status, item = _pull(repo, key, get)
        if _subject(item.get("title")) != choice.title:
            raise ValueError
        subject = choice.title
        body = _safe(item.get("body"), 4000)
        if body:
            subject += "\nPR 说明（作者陈述）\n" + body[:480] + ("…" if len(body) > 480 else "")
        patches, matches = _patches(get(f"/pulls/{key}/files?per_page=12", _MAX_BODY, array=True), excerpts)
        if _pull(repo, key, get)[0] != pin:
            raise ValueError
    text = subject + ("\n变更节选（部分文件）\n" + patches if patches else "\n没有可核实的变更片段")
    result = {"kind": choice.kind, "number": key, "status": status, "text": text,
              "has_patch": bool(patches), "matched_paths": matches}
    if explain and matches:
        # Only the verified, displayed patch. Never parse the author's title
        # or PR description as code, even if it resembles a unified diff.
        result["suggestion"] = explain(patches)
    return result, pin


def read(scope, name, sha, paths, changes):
    name, sha = source._repository(name), source._sha(sha)
    if not isinstance(changes, list) or not 1 <= len(changes) <= 2 or not isinstance(paths, list):
        raise ValueError
    selected = source._selection(paths) if paths else {}
    with app._api(scope) as api:
        repo, revision, tree, get = app._resolve(api, name)
        if revision != sha or not github_mcp.enabled():
            raise ValueError
        with app._locked(scope):
            grant, _ = app._current(scope, api.session)
            choices = []
            for key in changes:
                if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{40}", key):
                    raise ValueError
                choice = grant.choices.get(key)
                if not choice or choice.repo != _evidence_scope(repo) or choice.revision != sha:
                    raise ValueError
                choices.append(choice)
        if len({c.kind for c in choices}) != len(choices):
            raise ValueError
        sources = []
        if selected:
            _, files = source._tree(get, tree)
            with app._verify_blocked_selection(api, repo, revision, tree):
                sources = source._sources(get, files, selected)
        excerpts = {s["path"]: set(s["text"].splitlines()) for s in sources}
        pin = Pin(_evidence_scope(repo))
        for choice in sorted(choices, key=lambda c:c.kind):
            item, pin = _inspect(choice, get, excerpts)
            sources.append(item)
        if app._resolve(api, name)[:3] != (repo, revision, tree):
            raise ValueError
        commit = next((c.number for c in choices if c.kind == "commit"), "")
        return {"repo":repo.name, "sha":revision, "sources":sources}, replace(
            pin, commit=commit, grant=api.session.grant, snapshot=app.revision_digest(repo, revision, tree)
        )


def check(scope, name, sha, pin):
    with app._api(scope) as api:
        if pin.grant != api.session.grant:
            raise ValueError
        repo, revision, tree, get = app._resolve(api, name)
        if (_evidence_scope(repo) != pin.repo or sha != revision or not github_mcp.enabled()
                or (pin.number and _pull(repo, pin.number, get)[0].stamp != pin.stamp)):
            raise ValueError
        return app.revision_digest(repo, revision, tree)
