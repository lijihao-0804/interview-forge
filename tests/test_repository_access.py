"""Synthetic requests only. A source locator is local to this login and never leaves IF."""

from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from interview_forge.ai.chat import project_context
from interview_forge.services import auth
from interview_forge.services import github_app as app
from interview_forge.services import repository_access as access
from tests import test_project_materials as cases

GIT = "/api/chat/github"
REPO = "example/fixture"
REV = "a" * 40
FILE = "src/Sample.java"


class RepositoryAccess(unittest.TestCase):
    turn = cases.ProjectTurns.turn

    def setUp(self):
        cases.ProjectTurns.setUp(self)
        self.enterContext(patch.object(app, "enabled", return_value=True))
        self.inspect = self.enterContext(patch.object(app, "check", return_value="c" * 64))
        self.download = self.enterContext(
            patch.object(
                app,
                "read_bound",
                return_value=({
                    "repo": REPO,
                    "sha": REV,
                    "sources": [{"path": FILE, "text": "local code only"}],
                }, "c" * 64),
            )
        )
        self.login = project_context.Login.current(self.t.site.user, self.t.site.token)
        self.addCleanup(access.release, self.login.digest)

    def command(self, op, **data):
        return self.http.post(GIT, json={"op": op, "scope": self.scope, **data})

    def claim(self):
        resp = self.command("read", repo=REPO, sha=REV, paths=[FILE])
        self.assertEqual(resp.status_code, 200)
        self.assertIn("no-store", resp.headers["cache-control"])
        self.assertEqual(set(resp.json()), {"repo", "sha", "sources", "ref"})
        ref = resp.json()["ref"]
        self.assertRegex(ref, r"^[a-f0-9]{48}$")
        self.attachment["repository_ref"] = ref
        return ref

    def test_same_login_minimal_signed_body_and_replay(self):
        ref = self.claim()
        for _ in range(2):
            result = self.turn()
            self.assertIn("message.done", result.text)
            self.assertNotIn(ref, result.text)
        self.assertEqual(len(self.t.hub.sent), 1)
        sent = self.t.hub.sent[0]
        scope = access.local(self.login.digest, ref).scope_digest(self.login.owner, cases.FACTS)
        self.assertRegex(scope, r"^[a-f0-9]{64}$")
        self.assertEqual(sent["learning_context"]["facts"],
                         {"project": {"material": cases.FACTS, "scope_digest": scope}})
        self.assertNotIn(scope, result.text)
        for value in [REPO, REV, FILE, ref, "local code only", "repository_ref"]:
            self.assertNotIn(value, json.dumps(sent))
        self.inspect.assert_called_with(access.identity(self.login.digest), REPO, REV)
        self.assertTrue(self.command("disconnect").json()["disconnected"])
        self.assertEqual(self.command("verify", ref=ref).status_code, 403)
        self.assertEqual(self.turn(client_request_id="new-turn").status_code, 403)
        self.assertEqual(len(self.t.hub.sent), 1)

    def test_renewed_reference_is_not_a_new_request_but_another_revision_conflicts(self):
        ref = self.claim()
        row = access.local(self.login.digest, ref)
        first = row.scope_digest(self.login.owner, cases.FACTS)
        self.assertNotEqual(first, row.scope_digest(self.login.owner + 1, cases.FACTS))
        self.assertNotEqual(first, row.scope_digest(self.login.owner, cases.FACTS + "变动"))
        self.assertEqual(self.turn(project={**self.attachment, "scope_digest":first}).status_code, 400)
        self.assertIn("message.done", self.turn().text)
        self.assertNotEqual(ref, self.claim())
        self.assertIn("message.done", self.turn().text)
        self.inspect.return_value = "d" * 64
        newer = self.command("repin", repo=REPO, sha="b" * 40).json()["ref"]
        self.attachment["repository_ref"] = newer
        self.assertEqual(self.turn().status_code, 409)
        self.assertEqual(len(self.t.hub.sent), 1)

    def test_locator_cannot_be_embedded_in_the_summary(self):
        ref = self.claim()
        for locator in (ref, REPO.upper(), "PR #9", "ＰＲ＃１２", REV, REV[:9]):
            self.attachment["material"] = "【S1】本人：项目编号" + locator
            self.assertEqual(self.turn().status_code, 400)
        self.assertFalse(self.t.hub.sent)
        access.guard_summary(self.login.digest, ref, "团队：代码：HTTP/2 升级，30 MB/s。")

    def test_lost_remote_access_is_terminal_even_if_regranted(self):
        ref = self.claim()
        self.inspect.side_effect = ValueError("private alias")
        denied = self.turn()
        self.assertEqual(denied.status_code, 403)
        self.assertNotIn("private alias", denied.text)
        self.inspect.side_effect = None
        self.assertEqual(self.command("verify", ref=ref).status_code, 403)
        self.assertFalse(self.t.hub.sent)

    def test_repin_expiry_login_switch_and_release(self):
        old = self.claim()
        ref = self.command("repin", repo=REPO, sha="b" * 40).json()["ref"]
        self.assertEqual(self.command("verify", ref=old).status_code, 403)
        self.assertEqual(self.command("verify", ref=ref).status_code, 200)
        with patch.object(access, "time") as clock:
            clock.monotonic.return_value = 1e15
            self.assertEqual(self.command("verify", ref=ref).status_code, 403)
        self.command("release", ref=ref)
        self.assertEqual(self.command("verify", ref=ref).status_code, 403)
        valid = self.claim()
        for uid in [
            self.t.site.user["id"],
            auth.create_user("TestAccess", "other-pass-24")["id"],
        ]:
            self.http.cookies.set("forge_session", auth.create_session(uid))
            self.scope = self.http.get(cases.URL).json()["scope"]
            self.assertEqual(self.command("verify", ref=valid).status_code, 403)
            self.command("release", ref=valid)
            self.assertEqual(access.local(self.login.digest, valid).repo, REPO)

    def test_redirect_is_fixed_and_authorization_is_intentional(self):
        with patch.object(
            app, "begin", return_value="https://github.com/login/oauth/authorize"
        ) as begin:
            for params in [
                {},
                {"consent": False},
                {"consent": 1},
                {"consent": True, "token": "forbidden"},
            ]:
                self.assertEqual(self.command("begin", **params).status_code, 400)
            denied = self.http.post(
                GIT,
                json={"op": "begin", "scope": self.scope, "consent": True},
                headers={"Origin": "https://elsewhere.invalid"},
            )
            self.assertEqual(denied.status_code, 403)
            begin.assert_not_called()
            self.assertEqual(self.command("begin", consent=True).status_code, 200)
            begin.assert_called_once_with(access.identity(self.login.digest))
        with patch.object(app, "complete") as complete:
            for query in [
                "?state=sample&code=once&next=elsewhere",
                "?state=a&state=b&code=once",
                "?state=sample&code=once&iss=",
                "?state=sample&code=once&iss=https://github.com",
                "?state=sample&code=once&iss=https://github.com/login/oauth/",
                "?state=sample&code=once&iss=https://github.com.other.invalid/login/oauth",
                "?state=sample&code=once&iss=https://github.com/login/oauth&iss=https://github.com/login/oauth",
                "?state=sample&code=once&iss=https://github.com/login/oauth&code=twice",
                "?state=sample&code=once&iss=https://github.com/login/oauth&next=elsewhere",
                "?code=once",
            ]:
                resp = self.http.get(GIT + "/callback" + query, follow_redirects=False)
                self.assertEqual(resp.headers["location"], GIT + "/unavailable")
            complete.assert_not_called()
            resp = self.http.get(
                GIT + "/callback?state=sample&code=once", follow_redirects=False
            )
            self.assertEqual(resp.status_code, 303)
            self.assertEqual(resp.headers["location"], GIT + "/connected")
            self.assertIn("no-store", resp.headers["cache-control"])
            self.assertEqual(resp.headers["referrer-policy"], "no-referrer")
            complete.assert_called_once_with(
                access.identity(self.login.digest), "sample", "once"
            )
            complete.reset_mock()
            response = self.http.get(
                GIT + "/callback?code=again&iss=https%3A%2F%2Fgithub.com%2Flogin%2Foauth&state=updated",
                follow_redirects=False,
            )
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers["location"], GIT + "/connected")
            self.assertIn("no-store", response.headers["cache-control"])
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
            complete.assert_called_once_with(
                access.identity(self.login.digest), "updated", "again"
            )

    def test_account_disappears_during_fetch(self):
        self.download.side_effect = lambda *args: (
            auth.destroy_session(self.t.site.token) or {"repo": REPO, "sha": REV}
        )
        result = self.command("read", repo=REPO, sha=REV, paths=[FILE])
        self.assertEqual(result.status_code, 401)
        self.assertNotIn(REPO, result.text)
        self.assertFalse(self.t.hub.sent)
