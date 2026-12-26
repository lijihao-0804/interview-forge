"""Exercise the whole App grant, selected history and short-lived reference chain."""
import unittest
from unittest.mock import patch

from interview_forge.ai.errors import AIServiceError
from interview_forge.services import github_app as app
from interview_forge.services import github_history as history
from interview_forge.services import github_mcp as mcp
from interview_forge.services import repository_access as access
from tests import test_github_app as base

REV = "d" * 40
PREFIX = "https://github.com/" + base.REPO
PULL = base.ROOT + "/pulls/8"
PATCH = {"filename": "src/cache.py", "patch": "@@ -1 +1 @@\n-if now > expiry:\n+if now >= expiry:"}


def populate(fx):
    fx.install["permissions"]["pull_requests"] = "read"
    fx.add("src/cache.py", b"if now >= expiry:\n    del entries[key]\n")
    commit = {"sha": REV, "html_url": PREFIX + "/commit/" + REV,
              "commit": {"message": "Correct expiration boundary\n\nSigned-off-by: example"},
              "files": [PATCH, {"filename": ".env", "patch": "+private"},
                        {"filename": "bad.py", "patch": "+secret@example.invalid"}]}
    pr = {"number": 8, "html_url": PREFIX + "/pull/8", "title": "Test expiration boundary",
          "body": "The cache should miss at the exact expiry.", "state": "open", "merged": False,
          "base": {"repo": fx.repo, "sha": base.SHA}, "head": {"sha": REV}}
    fx.routes.update({base.ROOT + "/commits/" + REV + "?per_page=12": commit, PULL: pr,
                      PULL + "/files?per_page=12": [{"filename": "tests/test_cache.py",
                                                     "patch": "+assert read(expiry) is None"}]})
    return {"list_commits": [commit], "list_pull_requests": [pr]}


class HistoryTests(unittest.TestCase):
    def setUp(self):
        fx = self.fx = base.GithubAppTests()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        self.results = populate(fx)
        self.login = "synthetic-login"
        self.scope = access.identity(self.login)
        self.addCleanup(app.disconnect, self.scope)
        self.addCleanup(access.release, self.login)
        fx.login(self.scope)
        self.enterContext(patch.object(mcp, "enabled", return_value=True))
        self.call = self.enterContext(patch.object(mcp, "call", side_effect=lambda _, tool, args: self.results[tool]))

    def pick(self, kind):
        return history.history(self.scope, base.REPO, base.SHA, kind, 1)["entries"][0]["key"]

    def read(self, keys, scope=None, paths=None):
        return history.read(scope or self.scope, base.REPO, base.SHA, paths or [], keys)

    def test_blocked_source_keeps_history_choice_only_under_the_same_revision(self):
        blob = self.fx.add("tests/other.py", b"assert True\npassword = 'synthetic_only'\n")
        key = self.pick("commit")
        with self.assertRaises(app.source.BlockedFile):
            self.read([key], paths=["tests/other.py#L1"])
        result, _ = self.read([key], paths=["src/cache.py#L1"])
        self.assertEqual([s["kind"] for s in result["sources"]], ["code", "commit"])

        def change(path):
            if path.endswith(blob):
                self.fx.routes[base.HEAD]["commit"]["sha"] = "e" * 40

        self.fx.on_request = change
        with self.assertRaises(ValueError) as exc:
            self.read([key], paths=["tests/other.py#L1"])
        self.assertNotIsInstance(exc.exception, app.source.BlockedFile)

    def test_select_source_and_history_then_validate_pin(self):
        self.assertEqual(app.catalog(self.scope, base.REPO)["history"], ["commit", "pull"])
        c, p = self.pick("commit"), self.pick("pull")
        self.assertEqual(self.call.call_args_list[0].args[2],
                         {"owner": "Synthetic", "repo": "Project", "page": 1, "perPage": 10, "sha": base.SHA})
        self.assertEqual(self.call.call_args.args[2],
                         {"owner": "Synthetic", "repo": "Project", "page": 1, "perPage": 10,
                              "state": "all", "sort": "updated", "direction": "desc"})
        data, pin = self.read([p, c], paths=["src/cache.py#L1"])
        code, change, pull = data["sources"]
        self.assertEqual([change["kind"], pull["kind"]], ["commit", "pull"])
        self.assertIn("now >= expiry", code["text"])
        self.assertIn("-if now >", change["text"])
        self.assertIn("read(expiry)", pull["text"])
        self.assertEqual(change["matched_paths"], ["src/cache.py"])
        self.assertFalse(pull["matched_paths"])
        self.assertEqual(pull["status"], "未合并")
        for hidden in ("private", "example.invalid", "Signed-off", base.TOKEN):
            self.assertNotIn(hidden, str(data))
        ref = access.issue(self.login, base.REPO, base.SHA, pin)
        access.validate(self.login, ref)
        with self.assertRaises(ValueError):
            access.guard_summary(self.login, ref, "提交 " + REV[:9])
        with self.assertRaises(AIServiceError):
            access.validate("peer", ref)
        self.fx.routes[PULL]["body"] = "changed"
        with self.assertRaises(AIServiceError):
            access.validate(self.login, ref)
        with self.assertRaises(AIServiceError):
            access.local(self.login, ref)

    def test_discovery_refresh_does_not_discard_selected_evidence(self):
        self.fx.repo.update(size=1000, language="Python", pushed_at="2025-01-01T12:00:00Z")
        c, p = self.pick("commit"), self.pick("pull")
        self.fx.repo["pushed_at"] = "2025-01-01T12:01:00Z"
        for keys in ([c], [p], [c, p]):
            with self.subTest(count=len(keys), pull=p in keys):
                _, pin = self.read(keys, paths=["src/cache.py#L1"])
                ref = access.issue(self.login, base.REPO, base.SHA, pin)
                self.fx.repo.update(size=self.fx.repo["size"] + 1, language="JavaScript")
                access.validate(self.login, ref)
                self.assertIs(access.local(self.login, ref).pin, pin)
                self.fx.repo.update(language="Python")
                access.validate(self.login, ref)
                with patch.dict(self.fx.repo, {"id": 119}), patch.dict(self.fx.routes[base.ROOT], {"id": 119}):
                    with self.assertRaises(AIServiceError):
                        access.validate(self.login, ref)
                with self.assertRaises(AIServiceError):
                    access.local(self.login, ref)

    def test_rank_refresh_never_masks_a_new_default_head(self):
        _, pin = self.read([self.pick("commit")])
        ref = access.issue(self.login, base.REPO, base.SHA, pin)
        self.fx.repo.update(size=1900, pushed_at="2025-01-01T12:01:00Z")
        self.fx.routes[base.HEAD]["commit"]["sha"] = "e" * 40
        with self.assertRaises(AIServiceError):
            access.validate(self.login, ref)

    def test_no_forged_keys_cross_login_reuse_or_downgraded_permission(self):
        key = self.pick("pull")
        self.fx.login(base.OTHER)
        for keys in ([], [REV], [key, key], [key, "8"], [None]):
            with self.assertRaises(ValueError):
                self.read(keys)
        with self.assertRaises(ValueError):
            self.read([key], base.OTHER)
        self.fx.install["permissions"].pop("pull_requests")
        self.assertEqual(app.catalog(self.scope, base.REPO)["history"], ["commit"])
        with self.assertRaises(ValueError):
            self.pick("pull")
        with self.assertRaises(ValueError):
            self.read([key])
        self.assertEqual(self.call.call_count, 1)
        key = self.pick("commit")
        app.disconnect(self.scope)
        self.fx.login(self.scope)
        with self.assertRaises(ValueError):
            self.read([key])

    def test_history_refuses_changed_heads_and_unrelated_rows(self):
        for page in (False, 0, 6):
            with self.assertRaises(ValueError):
                history.history(self.scope, base.REPO, base.SHA, "pull", page)
        self.assertFalse(self.call.called)
        self.results["list_commits"][0]["html_url"] = "https://github.com/another/project/commit/" + REV
        with self.assertRaises(ValueError):
            self.pick("commit")
        key = self.pick("pull")
        self.fx.routes[PULL]["base"]["repo"] = {"full_name": base.REPO, "id": 77}
        with self.assertRaises(ValueError):
            self.read([key])
        self.fx.routes[PULL]["base"]["repo"] = self.fx.repo

        def advance(path):
            if "/files?" in path:
                self.fx.routes[PULL]["head"]["sha"] = "e" * 40
        self.fx.on_request = advance
        with self.assertRaises(ValueError):
            self.read([key])

    def test_disconnect_while_reading_mcp_discards_response(self):
        def withdrawn(*args):
            app.disconnect(self.scope)
            return self.results["list_commits"]
        self.call.side_effect = withdrawn
        with self.assertRaises(ValueError):
            self.pick("commit")

    def test_late_reference_from_previous_grant_cannot_reopen_under_same_login(self):
        _, pin = self.read([self.pick("commit")])
        app.disconnect(self.scope)
        self.fx.login(self.scope)
        ref = access.issue(self.login, base.REPO, base.SHA, pin)
        with self.assertRaises(AIServiceError):
            access.validate(self.login, ref)
