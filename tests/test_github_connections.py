"""Synthetic OAuth, login isolation, rotating grants and anonymous repository scoring."""
import base64
import json
import os
import secrets
import time
import unittest
from contextlib import closing
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx

from interview_forge.ai.chat import coach_client, project_context
from interview_forge.services import (
    auth,
    github_app,
    github_connections,
    repository_access,
)
from tests import test_github_app as fixtures
from tests import test_project_materials as projects
from tests.test_repository_access import GIT


def persistent_fixture(fx):
    github_app.time.time.side_effect = lambda: time.time() + fx.expiry
    fx.exchange.update(refresh_token="ghr_" + "x" * 35, refresh_token_expires_in=15897600)
    fx.routes["/user"] = {"id": 981}
    fx.repo.update(language="Python", size=14000, pushed_at="2025-01-01T00:00:00Z")
    return patch.dict(os.environ, IF_GITHUB_GRANT_KEY=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())


class Connections(unittest.TestCase):
    def setUp(self):
        self.client_class = httpx.AsyncClient
        projects.ProjectTurns.setUp(self)
        self.fx = fixtures.GithubAppTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.enterContext(persistent_fixture(self.fx))
        self.login = project_context.Login.current(self.t.site.user, self.t.site.token)
        self.ident = repository_access.identity(self.login.digest)
        self.addCleanup(github_app.disconnect, self.ident)
        self.addCleanup(repository_access.release, self.login.digest)

    def command(self, op, **args):
        return self.http.post(GIT, json={"scope": self.scope, "op": op, **args})

    def connect(self, **options):
        resp = self.command("begin", consent=True, **options)
        self.assertEqual(resp.status_code, 200)
        state = parse_qs(urlsplit(resp.json()["authorize"]).query)["state"][0]
        callback = self.http.get(GIT + "/callback?state=" + state + "&code=" + fixtures.CODE, follow_redirects=False)
        self.assertEqual(callback.headers["location"], GIT + "/connected")

    def switch(self, owner):
        token = auth.create_session(owner)
        self.http.cookies.set("forge_session", token)
        state = self.http.get(projects.URL).json()
        self.scope = state["scope"]
        self.addCleanup(github_app.disconnect, repository_access.identity(auth._session_digest(token)))
        return state

    def test_chat_preparation_never_guesses_or_uses_a_private_name_as_a_prompt(self):
        self.connect(remember=True)
        req = "读一下 Project 项目，深挖缓存过期"
        for args in ({"request":req},{"consent":1,"request":req},
                     {"consent":True,"request":req,"paths":["src/main.py"]}):
            self.assertEqual(self.command("prepare", **args).status_code, 400)
        for bad in ("不要看 Project 的仓库", "读 Project 密码=abcdef", "读 https://example.test/a"):
            self.assertEqual(self.command("prepare", request=bad, consent=True).json()["clarify"], "request")
        resp = self.command("prepare", request="读 unlisted/Project 深挖缓存", consent=True)
        self.assertEqual(resp.json()["clarify"], "name")
        from interview_forge.services.github_prepare import _target
        allowed = {n.lower():github_app._Repository(1,i,n) for i,n in enumerate(("One/Test-App","Two/TestApp"))}
        self.assertIsNone(_target(allowed, "用 TestApp 面试"))
        self.assertEqual(_target(allowed,"用 two/TestApp 面试").name, "Two/TestApp")
        self.assertFalse(any("/git/blobs/" in path for path in self.fx.urls))

    def test_private_branch_summaries_emit_only_closed_labels_and_literal_effects(self):
        from interview_forge.services.github_prepare import _decision
        self.assertEqual(_decision(["if team_queue_count >= 27:", "    return False"]),
                         "该分支在队列数量大于等于27时返回假。")
        self.assertEqual(_decision(["if retry_attempts > 3:", "    raise ValueError('internal')"]),
                         "该分支在重试次数大于3时抛出异常。")
        self.assertEqual(_decision(["if upload_attempts > 3:", "    return False"]),
                         "该分支在上传次数大于3时返回假。")
        for unsupported in ("return True if flag else False", "return payload", "return 'internal'"):
            self.assertEqual(_decision(["if retry_attempts > 3:", "    " + unsupported]), "")
        self.assertEqual(_decision(["if 2 < queue_count <= 7:", "    return True"]), "")
        self.assertEqual(_decision(["if user_internal >= 5:", "    return True"]), "")

    def test_comparisons_do_not_borrow_the_destination_or_previous_condition(self):
        from interview_forge.services.github_prepare import _delta, _describe

        line = "const queueReady = retry_attempts >= 3 && upload_count > 24;"
        summary = _describe([line], {"retry"})
        self.assertIn("重试次数大于等于3、上传数量大于24", summary)
        self.assertNotIn("队列次数", summary)
        self.assertNotIn("queueReady", summary)
        self.assertIn("数值大于256", _describe(["const shouldRetry = custom_metric > 256;"], set()))
        after = "const queueReady = upload_attempts >= 7;"
        change = "src/p.js\n@@ -2 +2 @@\n-" + after.replace("7", "5") + "\n+" + after
        delta = _delta(change, {"src/p.js": {after}}, {"upload"})
        self.assertIn("上传次数的判断条件从“大于等于5”改成“大于等于7”", delta)
        self.assertNotIn("队列", delta)

    def test_bound_change_needs_the_same_expression_and_a_visible_addition(self):
        from interview_forge.services.github_prepare import _delta
        shown = {"src/q.py":{"if queue_count >= 16:"}}
        body = "src/q.py\n@@ -1 +1 @@\n-if queue_count > 8:\n+if queue_count >= 16:"
        delta = _delta(body, shown, {"queue"})
        self.assertIn("从“大于8”改成“大于等于16”", delta)
        self.assertNotIn("queue_count", delta)
        for different in (
            body.replace("src/q.py","src/unrelated.py"),
            body.replace("count > 8", "rate > 8"),
            body.replace("\n+", "\n@@ -41 +41 @@\n+"),
            body.replace(">= 16", ">= 17"),
        ):
            self.assertNotIn("改成", _delta(different, shown, {"queue"}))

    def test_chat_preparation_binds_only_overlapping_changes_and_revokes(self):
        from tests.test_github_history import populate, REV, PULL, PATCH
        from interview_forge.services import github_mcp
        self.enterContext(patch.object(github_mcp, "enabled", return_value=True))
        data = populate(self.fx)
        self.fx.routes[fixtures.ROOT + "/commits?sha=" + fixtures.SHA + "&path=src%2Fcache.py&per_page=2"] = data["list_commits"]
        self.fx.routes[fixtures.ROOT + "/commits/" + REV + "/pulls?per_page=1"] = data["list_pull_requests"]
        self.connect(remember=True)
        def prepare():
            return self.command("prepare", request="用 Project 深挖缓存过期", consent=True)
        body = prepare().json()
        self.assertEqual([r["kind"] for r in body["sources"]], ["code","commit"])
        self.fx.routes[PULL + "/files?per_page=12"] = [PATCH]
        body = prepare().json()
        self.assertEqual([r["kind"] for r in body["sources"]], ["code","commit","pull"])
        for row in body["sources"]:
            self.assertTrue(row["suggestion"])
            for opaque in ("Project","expiry","src/","cache.py","Test expiration",REV):
                self.assertNotIn(opaque, row["suggestion"])
        self.assertEqual(self.command("verify",ref=body["ref"]).status_code,200)
        self.fx.routes[PULL]["body"] = "edited"
        self.assertEqual(self.command("verify",ref=body["ref"]).status_code,403)
        body = prepare().json()
        self.assertEqual(self.command("disconnect").status_code,200)
        self.assertNotEqual(self.command("verify",ref=body["ref"]).status_code,200)

    def test_chat_preparation_prefers_the_matching_implementation_over_an_early_declaration(self):
        from interview_forge.services import github_mcp
        self.enterContext(patch.object(github_mcp, "enabled", return_value=False))
        self.connect()
        self.fx.add("src/retry.py", b"class RetryBackoffAttempts:\n    LIMIT = 4\n" + b"\n"*64 +
                    b"def process(job):\n    if job.attempts >= 7:\n        raise Exception()\n"
                    b"    delay = backoff(job)\n    retry(job, delay)\n")
        result = self.command("prepare", request="用 Project 深挖重试", consent=True).json()
        excerpt = result["sources"][0]
        self.assertEqual(excerpt["start"],67)
        self.assertIn("大于等于7",excerpt["suggestion"])
        self.assertNotIn("LIMIT",excerpt["text"])

    def test_same_name_and_commit_cannot_substitute_a_different_repository_or_tree(self):
        self.connect(remember=True)
        for field in ("tree", "identifier", "installation"):
            with self.subTest(field=field):
                result = self.command("read", repo=fixtures.REPO, sha=fixtures.SHA, paths=["src/main.py#L1"])
                self.assertEqual(result.status_code, 200)
                ref = result.json()["ref"]
                self.assertEqual(self.command("verify", ref=ref).status_code, 200)
                if field == "tree":
                    self.fx.routes[fixtures.HEAD]["commit"]["commit"]["tree"]["sha"] = "d" * 40
                elif field == "identifier":
                    self.fx.repo["id"] = self.fx.routes[fixtures.ROOT]["id"] = 99
                else:
                    self.fx.install["id"] = 22
                    self.fx.routes[fixtures.REPOS.replace("/11/", "/22/")] = self.fx.routes[fixtures.REPOS]
                self.assertEqual(self.command("verify", ref=ref).status_code, 403)
                self.fx.routes[fixtures.HEAD]["commit"]["commit"]["tree"]["sha"] = fixtures.TREE
                self.fx.repo["id"] = self.fx.routes[fixtures.ROOT]["id"] = 12
                self.fx.install["id"] = 11
                self.assertEqual(self.command("verify", ref=ref).status_code, 403)
        self.assertFalse(self.t.hub.sent)

    def test_chat_preparation_filters_before_preview_and_rechecks_head(self):
        from interview_forge.services import github_mcp
        self.enterContext(patch.object(github_mcp, "enabled", return_value=False))
        self.connect()
        self.fx.add("src/queue.py", b"password = 'synthetic_only'\n")
        resp = self.command("prepare", consent=True, request="用 Project 深挖队列")
        self.assertEqual(resp.json(), {"clarify": "direction"})
        blob = self.fx.add("src/queue_limit.py", b"if queue.count >= 12:\n    raise Exception('private')\n")
        resp = self.command("prepare", consent=True, request="用 Project 深挖队列")
        self.assertEqual(len(resp.json()["sources"]),1)
        self.assertIn("大于等于12",resp.json()["sources"][0]["suggestion"])
        self.assertNotIn("synthetic_only",resp.text)
        def advance(path):
            if path.endswith(blob):
                self.fx.routes[fixtures.HEAD]["commit"]["sha"] = "e"*40
        self.fx.on_request = advance
        self.assertEqual(self.command("prepare", consent=True, request="用 Project 深挖队列").status_code,400)

    def test_relogin_resume_sealed_user_bound_and_disconnected_across_devices(self):
        self.connect(remember=True)
        ref = self.command("read", repo=fixtures.REPO, sha=fixtures.SHA, paths=["src/main.py#L1"]).json()["ref"]
        state = self.http.get(projects.URL).json()
        self.assertTrue(state["remembered"])
        with closing(auth.connect_auth()) as gate:
            sealed = gate.execute("SELECT sealed FROM github_connections").fetchone()[0]
            self.assertNotIn(fixtures.TOKEN.encode(), sealed)
            self.assertNotIn(self.fx.exchange["refresh_token"].encode(), sealed)
        other = auth.create_user("OtherDemo", "isolated-project-8")["id"]
        self.assertFalse(self.switch(other)["authorized"])
        self.assertEqual(self.command("repositories").status_code, 400)
        self.assertEqual(self.command("verify", ref=ref).status_code, 403)
        again = self.switch(self.login.owner)
        self.assertTrue(again["authorized"])
        self.assertNotEqual(again["connection"], state["connection"])
        self.assertEqual(self.command("repositories").json()["repositories"], [fixtures.REPO])
        self.assertEqual(len(self.fx.exchanges), 1)
        self.assertTrue(self.command("disconnect").json()["disconnected"])
        with self.assertRaises(ValueError):
            github_app.repositories(self.ident)
        with self.assertRaises(project_context.AIServiceError):
            repository_access.local(self.login.digest, ref)
        with closing(auth.connect_auth()) as gate:
            self.assertEqual(gate.execute("SELECT count(*) FROM github_connections").fetchone()[0], 0)

    def test_all_mode_needs_explicit_scope_and_strict_readonly_permissions(self):
        self.fx.install["repository_selection"] = "all"
        self.fx.routes[fixtures.REPOS]["repository_selection"] = "all"
        self.connect()
        self.assertFalse(self.command("repositories").json()["repositories"])
        self.connect(remember=True, include_all=True)
        self.switch(self.login.owner)
        self.assertEqual(self.command("repositories").json()["repositories"], [fixtures.REPO])
        self.fx.install["permissions"]["contents"] = "write"
        self.assertFalse(self.command("repositories").json()["repositories"])
        self.assertEqual(self.command("catalog", repo=fixtures.REPO).status_code, 400)

    def test_remember_requires_explicit_boolean_and_separate_key(self):
        for args in ({"remember": 1}, {"include_all": 1}, {"remember": "yes"}):
            self.assertEqual(self.command("begin", consent=True, **args).status_code, 400)
        with patch.dict(os.environ, IF_GITHUB_GRANT_KEY=""):
            self.assertFalse(self.http.get(projects.URL).json()["can_remember"])
            self.assertEqual(self.command("begin", consent=True, remember=True).status_code, 400)
            self.connect()
            self.assertFalse(self.switch(self.login.owner)["authorized"])
        self.assertNotIn("/user", self.fx.urls)

    def test_refresh_rotates_once_after_eight_hours_without_account_switch(self):
        self.connect(remember=True)
        previous = github_app.account_link(self.ident)
        refresh = self.fx.exchange["refresh_token"]
        updated = fixtures.TOKEN + "_second"
        self.fx.exchange.update(access_token=updated, refresh_token=refresh + "X")
        self.fx.expiry = 28801
        with patch.object(github_connections, "time", github_app.time), patch.object(fixtures, "TOKEN", updated):
            self.assertEqual(self.command("repositories").status_code, 200)
            self.switch(self.login.owner)
            self.assertEqual(self.command("repositories").status_code, 200)
        self.assertEqual(len(self.fx.exchanges), 2)
        self.assertEqual(self.fx.exchanges[1]["grant_type"], ["refresh_token"])
        self.assertEqual(self.fx.exchanges[1]["refresh_token"], [refresh])
        self.assertNotIn("code", self.fx.exchanges[1])
        previous.rejected(fixtures.TOKEN)
        previous.check()
        previous.rejected(updated)
        with self.assertRaises(ValueError):
            previous.check()

    def test_rotation_ownership_and_late_response_cannot_recreate_link(self):
        self.connect(remember=True)
        link = github_app.account_link(self.ident)
        with patch.object(github_connections, "time") as clock:
            clock.time.return_value = time.time() + 28801

            def race(pair):
                with self.assertRaises(ValueError):
                    link.load(lambda _: self.fail("second refresh"))
                github_connections.disconnect(self.login)
                return pair

            with self.assertRaises(ValueError):
                link.load(race)
        self.assertIsNone(github_connections.find(self.login, link.binding))

    def test_refresh_account_changed_and_disable_fail_closed(self):
        self.connect(remember=True)
        updated = fixtures.TOKEN + "_changed"
        self.fx.exchange.update(access_token=updated, refresh_token="ghr_" + "y" * 30)
        self.fx.routes["/user"]["id"] += 1
        self.fx.expiry = 28801
        with patch.object(github_connections, "time", github_app.time), patch.object(fixtures, "TOKEN", updated):
            self.assertEqual(self.command("repositories").status_code, 400)
            self.assertFalse(self.http.get(projects.URL).json()["authorized"])
            self.connect(remember=True)
        auth.set_user_active(self.t.site.user["username"], False)
        with closing(auth.connect_auth()) as db:
            self.assertFalse(db.execute("SELECT 1 FROM github_connections").fetchone())
        with self.assertRaises((ValueError, project_context.AIServiceError)):
            github_app.repositories(self.ident)

    def test_key_rotation_and_sealed_data_damage_fail_closed(self):
        self.connect(remember=True)
        origin = len(self.fx.urls)
        with patch.dict(os.environ, IF_GITHUB_GRANT_KEY=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()):
            self.assertEqual(self.command("repositories").status_code, 400)
            self.switch(self.login.owner)
            self.assertEqual(self.command("repositories").status_code, 400)
        with closing(auth.connect_auth()) as gate:
            gate.execute("UPDATE github_connections SET sealed=zeroblob(90)")
        self.assertEqual(self.command("repositories").status_code, 400)
        self.assertEqual(len(self.fx.urls), origin)
        self.assertEqual(self.command("disconnect").status_code, 200)

    def test_revocation_after_first_request_and_during_pending_oauth(self):
        self.connect(remember=True)
        self.fx.on_request = lambda _: github_connections.disconnect(self.login)
        self.assertEqual(self.command("repositories").status_code, 400)
        self.assertEqual(self.fx.urls[-1], fixtures.INSTALLS)
        self.fx.on_request = None
        url = self.command("begin", consent=True, remember=True).json()["authorize"]
        state = parse_qs(urlsplit(url).query)["state"][0]
        github_connections.disconnect(self.login)
        redirect = self.http.get(GIT + "/callback?state=" + state + "&code=" + fixtures.CODE, follow_redirects=False)
        self.assertEqual(redirect.headers["location"], GIT + "/unavailable")
        self.assertFalse(self.http.get(projects.URL).json()["authorized"])

    def test_picker_language_filter_and_unavailable_recommendation_never_open_a_fallback(self):
        self.connect(remember=True)
        with patch("interview_forge.ai.chat.repository_choice._choose") as choose:
            self.assertEqual(self.command("recommend", consent=True, language="go").json(), {"clarify": "no_match"})
            choose.assert_not_awaited()
            choose.side_effect = httpx.ReadError("synthetic failure")
            self.assertEqual(self.command("recommend", consent=True, language="python").status_code, 400)
            body = choose.await_args.args[1]
            self.assertEqual(body["target_language"], "python")
            self.assertEqual(len(body["candidates"]), 1)
            self.assertNotIn(fixtures.FILES, self.fx.urls)
            self.assertEqual(self.command("repositories").json()["repositories"], [fixtures.REPO])

    def test_large_picker_shortlists_locally_and_protects_undated_sets(self):
        self.connect(remember=True)
        listing = self.fx.routes[fixtures.REPOS]
        listing["repositories"].extend(
            {"id": 80 + i, "full_name": f"Synthetic/Example{i}", "language": "Java",
             "pushed_at": f"2025-02-{i:02d}T12:00:00Z"} for i in range(1, 22)
        )
        listing["total_count"] = 22
        with patch("interview_forge.ai.chat.repository_choice._choose") as choose:
            choose.return_value = {"decision": "clarify", "candidate": None, "reason": "ambiguous"}
            result = self.command("recommend", consent=True)
            self.assertEqual(result.json(), {"clarify": "ambiguous"})
            rows = choose.await_args.args[1]["candidates"]
            self.assertEqual(len(rows), 20)
            self.assertTrue(all(r["language"] == "java" for r in rows))
            self.assertNotIn("2025", json.dumps(rows))
            for r in listing["repositories"]:
                r.pop("pushed_at")
            self.assertEqual(self.command("recommend", consent=True).json(), {"clarify": "too_many"})
            choose.assert_awaited_once()

    def test_blocked_file_does_not_return_siblings_or_override_changed_grant(self):
        self.connect(remember=True)
        blob = self.fx.add("tests/test_other.py", b"assert 2\n" + b"\n"*85 + b"password='synthetic_only'\n")
        args = dict(repo=fixtures.REPO, sha=fixtures.SHA, paths=["src/main.py#L1", "tests/test_other.py#L1"])
        x = self.command("read", **args)
        self.assertEqual(x.status_code, 422)
        self.assertEqual(set(x.json()), {"error", "error_category", "blocked_index"})
        self.assertEqual(x.json()["error_category"], "github_file_blocked")
        self.assertEqual(x.json()["blocked_index"], 1)
        self.assertNotIn("synthetic_only", x.text)
        self.assertNotIn("return 42", x.text)
        self.assertNotIn("test_other", x.text)
        x = self.command("read", **{**args, "paths": args["paths"][:1]})
        self.assertEqual(x.status_code, 200)

        def withdraw(path):
            if path.endswith(blob):
                self.fx.install["suspended_at"] = "now"

        self.fx.on_request = withdraw
        x = self.command("read", **args)
        self.assertEqual(x.status_code, 400)
        self.assertNotIn("blocked_index", x.json())

    def test_directory_timeout_is_not_reported_as_revoked_or_retried(self):
        self.connect(remember=True)
        self.fx.routes[fixtures.FILES] = httpx.ReadTimeout("untrusted detail")
        r = self.command("catalog", repo=fixtures.REPO)
        self.assertEqual(r.status_code, 504)
        self.assertEqual(r.json()["error_category"], "github_timeout")
        self.assertNotIn("untrusted", r.text)
        self.assertEqual(self.fx.urls.count(fixtures.FILES), 1)

    def test_picker_push_rank_is_opt_in_anonymous_and_ties_stay_tied(self):
        self.connect(remember=True)
        listing = self.fx.routes[fixtures.REPOS]
        others = [
            {"id": 51 + i, "full_name": f"Synthetic/Peer{i}", "language": "Python", "size": 14000,
             "pushed_at": day + "T00:00:00Z"}
            for i, day in enumerate(("2024-12-31", "2024-12-31", "2024-12-30"))
        ]
        listing["repositories"].extend(others)
        listing["total_count"] = 4

        async def select(login, body, guard):
            guard()
            rows = body["candidates"]
            self.assertEqual(set(body), {"target_language", "candidates", "expires_at", "tie_break"})
            self.assertEqual(body["tie_break"], "latest_push")
            self.assertEqual(sorted(r["push_rank"] for r in rows), [1, 2, 2, 4])
            for row in rows:
                self.assertEqual(set(row), {"language", "code", "size", "recent", "push_rank"})
                self.assertEqual(row["language"], "python")
            self.assertNotIn("Synthetic", json.dumps(rows))
            self.assertNotIn("T00:", json.dumps(rows))
            code = next(r["code"] for r in rows if r["push_rank"] == 1)
            return {"decision": "recommend", "candidate": code, "reason": "latest_push"}

        args = dict(consent=True, language="python", tie_break="latest_push")
        with patch("interview_forge.ai.chat.repository_choice._choose", side_effect=select) as choose:
            result = self.command("recommend", **args)
            self.assertEqual(result.json()["repo"], fixtures.REPO)
            self.assertEqual(result.json()["tie_break"], "latest_push")
            self.assertFalse(any("/git/blobs" in path for path in self.fx.urls))
            choose.assert_awaited_once()
        self.fx.urls.clear()
        with patch("interview_forge.ai.chat.repository_choice._choose") as choose:
            for extra in ({"tie_break": None}, {"tie_break": True}, {"tie_break": "other"}, {"push_rank": 1}):
                self.assertEqual(self.command("recommend", consent=True, **extra).status_code, 400)
            choose.assert_not_awaited()
            others[0]["pushed_at"] = self.fx.repo["pushed_at"]
            choose.return_value = {"decision": "clarify", "candidate": None, "reason": "ambiguous"}
            self.assertEqual(self.command("recommend", **args).json(), {"clarify": "ambiguous"})
            rows = choose.await_args.args[1]["candidates"]
            self.assertEqual(sorted(r["push_rank"] for r in rows), [1, 1, 3, 4])
            choose.return_value = {"decision": "recommend", "candidate": "R01", "reason": "latest_push"}
            self.assertEqual(self.command("recommend", consent=True).status_code, 400)
            others[0].pop("pushed_at")
            self.assertEqual(self.command("recommend", **args).status_code, 400)
            for call in choose.await_args_list[-2:]:
                self.assertNotIn("tie_break", call.args[1])
                self.assertTrue(all("push_rank" not in row for row in call.args[1]["candidates"]))
            self.assertNotIn(fixtures.FILES, self.fx.urls)

    def test_pick_and_open_only_an_authorized_catalog_no_source_or_credentials(self):
        self.connect(remember=True)
        self.fx.routes[fixtures.REPOS]["repositories"].append({
            "id": 45, "full_name": "Synthetic/Other", "language": "sensitive untrusted language",
        })
        self.fx.routes[fixtures.REPOS]["total_count"] = 2
        self.assertEqual(self.command("recommend", consent=1).status_code, 400)
        self.assertEqual(self.command("recommend", consent=True, repo=fixtures.REPO).status_code, 400)
        self.assertEqual(self.command("recommend", consent=True, language="python-injected").status_code, 400)
        records = []
        outcome = "select"

        def route(request):
            records.append(request.method)
            if request.method == "PUT":
                return httpx.Response(200, json={"conversation_id": request.url.path.split("/")[-1],
                                                 "thread_id": str(uuid4())})
            if request.method == "DELETE":
                return httpx.Response(204)
            self.assertTrue(request.url.path.endswith("/repository-choice"))
            text = request.content.decode()
            for private in [fixtures.REPO, fixtures.TOKEN, "Synthetic", "src/", "sensitive", fixtures.SHA]:
                self.assertNotIn(private, text)
            body = json.loads(text)
            self.assertEqual(set(body), {"candidates", "expires_at"})
            self.assertEqual(len(body["candidates"]), 2)
            for row in body["candidates"]:
                self.assertLessEqual(set(row), {"code", "language", "recent", "size"})
            code = next(row["code"] for row in body["candidates"] if row["language"] == "python")
            if outcome == "withdraw":
                self.fx.install["suspended_at"] = "now"
            if outcome == "ambiguous":
                return httpx.Response(200, json={"candidate": None, "decision": "clarify", "reason": "ambiguous"})
            return httpx.Response(200, json={"candidate": "R99" if outcome == "forge" else code,
                                             "decision": "recommend", "reason": "evidence"})

        def client(subject):
            return self.client_class(base_url=coach_client.base_url(), transport=httpx.MockTransport(route))
        with patch.object(coach_client, "_client", client):
            for outcome in ("select", "ambiguous", "forge", "withdraw"):
                records.clear()
                self.fx.urls.clear()
                result = self.command("recommend", consent=True)
                self.assertEqual(records, ["PUT", "POST", "DELETE"])
                if outcome == "select":
                    self.assertEqual(result.json()["repo"], fixtures.REPO)
                    self.assertIn(fixtures.FILES, self.fx.urls)
                    self.assertFalse(any("/git/blobs" in path for path in self.fx.urls))
                else:
                    self.assertNotIn(fixtures.FILES, self.fx.urls)
                    if outcome == "ambiguous":
                        self.assertEqual(result.json(), {"clarify": "ambiguous"})
                    else:
                        self.assertEqual(result.status_code, 400)
