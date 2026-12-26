"""One-turn, explicitly approved project facts. Never persist a résumé or repository excerpt."""

from __future__ import annotations

import hmac
from contextlib import closing
from dataclasses import dataclass, field

from interview_forge.ai.chat import voice_practice
from interview_forge.ai.errors import AIServiceError
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import _session_digest, connect_auth

PROMPT = "请根据本次确认的项目材料追问我一个问题。"


@dataclass(frozen=True)
class Login:
    owner: int
    digest: str = field(repr=False)
    scope: str = field(repr=False)

    @classmethod
    def current(cls, user, cookie, supplied=None):
        owner = int(user["id"])
        if not cookie:
            raise AIServiceError("project_login", "请重新登录。", status=401)
        login = cls(
            owner,
            _session_digest(cookie),
            hmac.digest(
                cookie.encode(), f"project-materials/{owner}".encode(), "sha256"
            ).hex(),
        )
        if supplied is not None and (
            type(supplied) is not str
            or not supplied.isascii()
            or not hmac.compare_digest(login.scope, supplied)
        ):
            raise AIServiceError(
                "project_scope", "登录已变化，请重新确认资料。", status=403
            )
        login.check()
        return login

    def check(self, gate=None):
        if gate is None:
            with closing(connect_auth()) as db:
                self.check(db)
            return
        if not gate.execute(
            """SELECT 1 FROM sessions s JOIN users u ON s.user_id=u.id
               WHERE s.token=? AND u.id=? AND u.is_active=1 AND s.expires_at>?""",
            (self.digest, self.owner, server_runtime.now_iso()),
        ).fetchone():
            raise AIServiceError(
                "project_login", "登录已过期，请重新确认资料。", status=401
            )


@dataclass(frozen=True)
class Attachment:
    login: Login = field(repr=False)
    material: str = field(repr=False)
    refs: list | None = field(repr=False, default=None)
    repository: str | None = field(repr=False, default=None)
    scope_digest: str | None = field(repr=False, default=None)

    def check(self, gate):
        self.login.check(gate)
        if self.repository is not None:
            from interview_forge.services.repository_access import local

            local(self.login.digest, self.repository, gate=gate)
        if self.refs is not None:
            from interview_forge.services.personal_documents import verify_current

            verify_current(self.login.owner, self.refs, gate)

    @property
    def facts(self):
        project = {"material": self.material}
        if self.scope_digest is not None:
            project["scope_digest"] = self.scope_digest
        return {"project": project}


def validate(payload, user, cookie):
    body = payload["project"]
    if (
        set(payload) != {"message", "client_request_id", "project"}
        or payload["message"] != PROMPT
        or type(body) is not dict
        or set(body) - {"document_refs", "repository_ref"}
        != {"consent", "scope", "material"}
        or body["consent"] is not True
        or not body["scope"]
    ):
        raise ValueError("项目追问需单独确认，不可附带其他内容。")
    login = Login.current(user, cookie, body["scope"])
    material = body["material"]
    try:
        fact_count = voice_practice.project_facts(material)
    except (TypeError, ValueError):
        raise ValueError(
            f"请仅保留 1 至 8 条脱敏事实，共不超过 {voice_practice.PROJECT_LIMIT} 字。去掉联系方式、路径、链接或指令。"
        ) from None
    refs = body.get("document_refs")
    if "document_refs" in body:
        from interview_forge.services.personal_documents import verify

        if type(refs) is not list or not 1 <= len(refs) <= fact_count:
            raise ValueError("请核实所选来源。")
        verify(user, cookie, refs)
    repository = body.get("repository_ref")
    scope_digest = None
    if "repository_ref" in body:
        from interview_forge.services.repository_access import guard_summary, validate as check_repo

        if not isinstance(repository, str) or repository in material:
            raise ValueError("请核实所选仓库来源。")
        guard_summary(login.digest, repository, material)
        row = check_repo(login.digest, repository)
        scope_digest = row.scope_digest(login.owner, material)
        login.check()
    return Attachment(login, material, refs, repository, scope_digest)
