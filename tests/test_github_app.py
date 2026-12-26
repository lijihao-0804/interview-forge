"""Offline GitHub App protocol tests. Every connection uses synthetic MockTransport data."""
import base64
import gzip
import hashlib
import json
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx

from interview_forge.services import github_app as app

SCOPE = "1" * 64
OTHER = "2" * 64
ENV = {
    "IF_GITHUB_APP_ID": "71234",
    "IF_GITHUB_APP_CLIENT_ID": "Iv1.synthetic-client",
    "IF_GITHUB_APP_CLIENT_SECRET": "synthetic-secret-never-display",
    "IF_GITHUB_APP_REDIRECT_URI": "https://site.invalid/api/chat/github/callback",
}
TOKEN = "ghu_synthetic_user_access_for_tests"
CODE = "single-use-synthetic-code"
REFRESH = "synthetic-ignored-refresh-token"
REPO = "Synthetic/Project"
SHA = "b" * 40
TREE = "c" * 40
INSTALLS = "/user/installations?per_page=100&page=1"
REPOS = "/user/installations/11/repositories?per_page=100&page=1"
ROOT = "/repos/" + REPO
HEAD = ROOT + "/branches/main"
FILES = ROOT + "/git/trees/" + TREE + "?recursive=1"


class GithubAppTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ENV))
        for scope in (SCOPE, OTHER):
            app.disconnect(scope)
            self.addCleanup(app.disconnect, scope)
        self.urls, self.exchanges = [], []
        self.expiry = 0
        clock = self.enterContext(patch.object(app, "time"))
        clock.monotonic.side_effect = lambda: time.monotonic() + self.expiry
        self.exchange = {"access_token": TOKEN, "token_type": "bearer", "scope": "",
                         "expires_in": 28800, "refresh_token": REFRESH}
        self.install = {"id": 11, "app_id": 71234, "account": {"login": "Synthetic"},
                        "repository_selection": "selected", "suspended_at": None,
                        "permissions": {"metadata": "read", "contents": "read"}}
        self.repo = {"id": 12, "full_name": REPO, "permissions": {"pull": True}, "private": True}
        self.routes = {
            INSTALLS: {"total_count": 1, "installations": [self.install]},
            REPOS: {"total_count": 1, "repository_selection": "selected", "repositories": [self.repo]},
            ROOT: {**self.repo, "visibility": "private", "default_branch": "main"},
            HEAD: {"name": "main", "commit": {"sha": SHA, "commit": {"tree": {"sha": TREE}}}},
            FILES: {"sha": TREE, "truncated": False, "tree": []},
        }
        self.blob = self.add("src/main.py", b"def f():\n    return 42\n")
        self.on_request = None
        real_client = httpx.Client

        def client(**kwargs):
            self.assertIs(kwargs["trust_env"], False)
            self.assertIs(kwargs["follow_redirects"], False)
            return real_client(transport=httpx.MockTransport(self.receive), **kwargs)

        # Keep the local site and Coach transports independent of the GitHub fixture.
        from types import SimpleNamespace
        self.enterContext(patch.object(app, "httpx", SimpleNamespace(
            Client=client, Timeout=httpx.Timeout, HTTPError=httpx.HTTPError, InvalidURL=httpx.InvalidURL,
        )))

    def add(self, path, data, mode="100644"):
        sha = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
        self.routes[FILES]["tree"].append({"type": "blob", "mode": mode, "sha": sha, "size": len(data),
                                           "path": path, "url": "https://unused.invalid/untrusted"})
        self.routes[ROOT + "/git/blobs/" + sha] = {
            "sha": sha, "size": len(data), "encoding": "base64", "content": base64.b64encode(data).decode(),
        }
        return sha

    def receive(self, request):
        self.assertEqual(request.url.scheme, "https")
        self.assertIsNone(request.url.port)
        self.assertFalse(request.url.userinfo)
        self.assertNotIn("cookie", request.headers)
        self.assertNotIn("proxy-authorization", request.headers)
        self.assertEqual(request.headers["accept-encoding"],
                         "gzip" if request.url.raw_path.decode("ascii") == FILES else "identity")
        self.assertTrue(all(0 < v <= 4 for v in request.extensions["timeout"].values()))
        path = request.url.raw_path.decode("ascii")
        for private in (CODE, TOKEN, REFRESH, ENV["IF_GITHUB_APP_CLIENT_SECRET"], SCOPE, OTHER):
            self.assertNotIn(private, str(request.url))
        if request.method == "POST":
            self.assertEqual(str(request.url), "https://github.com/login/oauth/access_token")
            self.assertNotIn("authorization", request.headers)
            self.assertEqual(request.headers["accept"], "application/json")
            self.exchanges.append(parse_qs(request.content.decode()))
            value = self.exchange
        else:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.host, "api.github.com")
            self.assertEqual(request.headers["authorization"], "Bearer " + TOKEN)
            self.assertEqual(request.content, b"")
            self.assertIn(path, self.routes)
            self.urls.append(path)
            value = self.routes[path]
        if self.on_request:
            self.on_request(path)
        if isinstance(value, Exception):
            raise value
        if isinstance(value, httpx.Response):
            return value
        return httpx.Response(200, json=value, headers={
            "Set-Cookie": "unexpected=synthetic; Path=/", "Link": '<https://unused.invalid/>; rel="next"',
        })

    def deny(self, operation, *args):
        with self.assertRaises(ValueError) as error:
            operation(*args)
        message = str(error.exception)
        self.assertRegex(message, r"[\u4e00-\u9fff]")
        for private in (CODE, TOKEN, REFRESH, ENV["IF_GITHUB_APP_CLIENT_SECRET"], REPO, SCOPE, OTHER):
            self.assertNotIn(private, message)

    def begin(self, scope=SCOPE):
        return parse_qs(urlsplit(app.begin(scope)).query)["state"][0]

    def login(self, scope=SCOPE):
        self.assertIsNone(app.complete(scope, self.begin(scope), CODE))

    def test_configuration_scope_and_fixed_callback(self):
        self.assertTrue(app.enabled())
        for key in ENV:
            with patch.dict(os.environ, {key: ""}):
                self.assertFalse(app.enabled())
                self.deny(app.begin, SCOPE)
        for uri in ("http://public.invalid", "https://user@site.invalid", "https://site.invalid:99999",
                    "https://site.invalid/x", "https://site.invalid/?next=", "https://site.invalid/#"):
            with patch.dict(os.environ, IF_GITHUB_APP_REDIRECT_URI=uri + app.CALLBACK_PATH):
                self.assertFalse(app.enabled())
        with patch.dict(os.environ, IF_GITHUB_APP_REDIRECT_URI="http://127.0.0.1:8765" + app.CALLBACK_PATH):
            self.assertTrue(app.enabled())
        for scope in (None, "", "F" * 64, "f" * 63, SCOPE + "\n", ["invalid"]):
            self.deny(app.begin, scope)
            self.deny(app.disconnect, scope)
            self.deny(app.repositories, scope)
        self.assertEqual((self.urls, self.exchanges), ([], []))

    def test_web_flow_pkce_state_isolation_and_single_use(self):
        url = urlsplit(app.begin(SCOPE))
        self.assertEqual((url.scheme, url.netloc, url.path), ("https", "github.com", "/login/oauth/authorize"))
        params = parse_qs(url.query)
        self.assertEqual(set(params), {"state", "client_id", "redirect_uri", "code_challenge",
                                       "code_challenge_method", "allow_signup"})
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertEqual(params["redirect_uri"], [ENV["IF_GITHUB_APP_REDIRECT_URI"]])
        self.assertNotIn(SCOPE, url.query)
        self.assertNotIn(ENV["IF_GITHUB_APP_CLIENT_SECRET"], url.query)
        state = params["state"][0]
        self.assertGreaterEqual(len(state), 43)
        other_state = self.begin(OTHER)
        self.assertNotEqual(other_state, state)
        self.deny(app.complete, OTHER, state, CODE)
        self.deny(app.complete, SCOPE, other_state, CODE)
        self.deny(app.complete, SCOPE, "异常", CODE)
        self.deny(app.repositories, SCOPE)
        self.assertFalse(self.exchanges)
        self.assertIsNone(app.complete(SCOPE, state, CODE))
        self.deny(app.complete, SCOPE, state, CODE)
        form, = self.exchanges
        verifier = form["code_verifier"][0]
        self.assertRegex(verifier, r"^[a-zA-Z0-9._~-]{43,128}$")
        digest = hashlib.sha256(verifier.encode()).digest()
        self.assertEqual(params["code_challenge"], [base64.urlsafe_b64encode(digest).decode().rstrip("=")])
        self.assertEqual(form, {"client_id": params["client_id"], "client_secret": [ENV["IF_GITHUB_APP_CLIENT_SECRET"]],
                                "redirect_uri": params["redirect_uri"], "code": [CODE], "code_verifier": [verifier]})
        self.assertEqual(app.repositories(SCOPE), [REPO])
        self.deny(app.repositories, OTHER)
        self.assertEqual(self.urls, [INSTALLS, REPOS] * 2)
        self.assertNotIn(REFRESH, vars(app._sessions[SCOPE]).values())
        self.assertNotIn(TOKEN, repr(app._sessions[SCOPE]))

    def test_expiry_replacement_disconnect_and_config_rotation(self):
        first = self.begin()
        self.expiry += 300
        self.deny(app.complete, SCOPE, first, CODE)
        self.assertFalse(self.exchanges)
        self.login()
        self.expiry += 900
        self.deny(app.repositories, SCOPE)
        self.exchange["expires_in"] = 60
        self.login()
        self.expiry += 31
        self.deny(app.repositories, SCOPE)
        self.login()
        stale = self.begin()
        self.deny(app.repositories, SCOPE)
        newer = self.begin()
        self.deny(app.complete, SCOPE, stale, CODE)
        app.disconnect(SCOPE)
        self.deny(app.complete, SCOPE, newer, CODE)
        self.login()
        with patch.dict(os.environ, IF_GITHUB_APP_CLIENT_SECRET="rotated-synthetic"):
            self.deny(app.repositories, SCOPE)
        self.deny(app.repositories, SCOPE)
        self.login()
        with patch.dict(os.environ, IF_GITHUB_APP_CLIENT_ID=""):
            self.assertIsNone(app.disconnect(SCOPE))
        self.deny(app.repositories, SCOPE)
        self.assertFalse(self.urls)

    def test_failed_exchange_consumes_state_without_accepting_long_lived_tokens(self):
        valid = self.exchange
        for response in (
            {"access_token": TOKEN, "token_type": "bearer"},
            {**valid, "expires_in": True}, {**valid, "expires_in": 999999},
            {**valid, "token_type": "basic"}, {**valid, "scope": "repo"},
            {**valid, "access_token": "ghp_" + "x" * 36}, {**valid, "error": REFRESH},
            httpx.Response(307, headers={"Location": "https://unused.invalid/" + CODE}),
            httpx.Response(200, content=b"not-json"), httpx.ReadTimeout(TOKEN),
        ):
            self.exchange = response
            state = self.begin()
            count = len(self.exchanges)
            self.deny(app.complete, SCOPE, state, CODE)
            self.deny(app.complete, SCOPE, state, CODE)
            self.deny(app.repositories, SCOPE)
            self.assertEqual(len(self.exchanges), count + 1)
        state = self.begin()
        self.deny(app.complete, SCOPE, state, "")
        self.deny(app.complete, SCOPE, state, CODE)
        self.assertFalse(self.urls)

    def test_concurrent_callbacks_exchange_at_most_once(self):
        state = self.begin()
        barrier = Barrier(2)

        def finish(_):
            barrier.wait(timeout=4)
            try:
                app.complete(SCOPE, state, CODE)
            except ValueError:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(finish, range(2)), [True, False])
        self.assertEqual(len(self.exchanges), 1)

    def test_late_exchange_cannot_restore_disconnected_or_newer_grant(self):
        self.on_request = lambda _: app.disconnect(SCOPE)
        self.deny(app.complete, SCOPE, self.begin(), CODE)
        self.deny(app.repositories, SCOPE)
        pending = []
        self.on_request = lambda _: pending.append(self.begin())
        self.deny(app.complete, SCOPE, self.begin(), CODE)
        self.deny(app.repositories, SCOPE)
        self.on_request = None
        app.complete(SCOPE, pending[0], CODE)
        self.assertEqual(app.repositories(SCOPE), [REPO])

    def test_replacing_one_login_does_not_affect_another_and_list_rechecks_grants(self):
        self.login()
        self.login(OTHER)
        self.begin(SCOPE)
        self.deny(app.repositories, SCOPE)
        self.assertEqual(app.repositories(OTHER), [REPO])
        app.disconnect(SCOPE)
        self.assertEqual(app.check(OTHER, REPO, SHA), app.revision_digest(app._Repository(11, 12, REPO), SHA, TREE))

        def withdraw(path):
            if path == REPOS:
                self.install["permissions"]["contents"] = "write"

        self.on_request = withdraw
        self.urls.clear()
        self.deny(app.repositories, OTHER)
        self.assertEqual(self.urls, [INSTALLS, REPOS, INSTALLS])

    def test_only_selected_minimal_installations_intersect_the_users_readable_repos(self):
        self.login()
        invalid = ({"repository_selection": "all"}, {"app_id": 7}, {"suspended_at": "yesterday"},
                   {"permissions": {"contents": "read"}},
                   {"permissions": {"metadata": "read", "contents": "write"}},
                   {"permissions": {**self.install["permissions"], "issues": "read"}})
        for override in invalid:
            with patch.dict(self.install, override):
                self.assertEqual(app.repositories(SCOPE), [])
                self.deny(app.catalog, SCOPE, REPO)
        self.assertEqual(self.urls, [INSTALLS] * (len(invalid) * 2))
        for override in ({"disabled": True}, {"permissions": {"pull": False}}):
            with patch.dict(self.repo, override):
                self.assertEqual(app.repositories(SCOPE), [])
                self.deny(app.check, SCOPE, REPO, SHA)
        with patch.dict(self.routes[REPOS], repository_selection="all"):
            self.deny(app.repositories, SCOPE)
        self.deny(app.read, SCOPE, "Synthetic/Unselected", SHA, ["src/main.py"])
        self.deny(app.catalog, SCOPE, "https://unused.invalid/x/y")
        self.assertNotIn(ROOT, self.urls)

    def test_only_tree_accepts_a_bounded_single_gzip_member(self):
        self.login()
        packed = gzip.compress(json.dumps(self.routes[FILES]).encode())

        def encoded(body, size=None):
            return httpx.Response(200, stream=httpx.ByteStream(body), headers={
                "Content-Encoding": "gzip", "Content-Length": str(len(body) if size is None else size),
            })

        self.routes[FILES] = encoded(packed)
        self.assertEqual(app.catalog(SCOPE, REPO)["sha"], SHA)
        for bad in (encoded(packed[:-1]), encoded(packed + packed), encoded(packed, len(packed) - 1),
                    encoded(b"not gzip"), encoded(gzip.compress(b" " * app.source._TREE_BYTES + b"{}"))):
            self.routes[FILES] = bad
            self.deny(app.catalog, SCOPE, REPO)
        self.routes[ROOT] = encoded(gzip.compress(json.dumps(self.routes[ROOT]).encode()))
        self.deny(app.catalog, SCOPE, REPO)

    def test_catalog_pinned_read_check_and_shared_source_validation(self):
        self.login()
        self.add(".hidden.py", b"not selectable")
        self.add("symlink.py", b"src/main.py", mode="120000")
        before = [INSTALLS, REPOS, ROOT, HEAD]
        self.assertEqual(app.catalog(SCOPE, f"https://github.com/{REPO}"), {
            "repo": REPO, "sha": SHA, "truncated": False,
            "files": [{"path": "src/main.py", "kind": "code", "size": 23, "blob": self.blob}],
        })
        self.assertEqual(self.urls, before + [FILES] + before)
        self.urls.clear()
        self.assertEqual(app.read(SCOPE, REPO, SHA, ["src/main.py#L2-L2"]), {
            "repo": REPO, "sha": SHA, "sources": [
                {"path": "src/main.py", "kind": "code", "text": "    return 42", "start": 2, "end": 2}
            ],
        })
        self.assertEqual(self.urls, before + [FILES, ROOT + "/git/blobs/" + self.blob] + before)
        self.urls.clear()
        self.assertEqual(app.check(SCOPE, REPO.lower(), SHA), app.revision_digest(app._Repository(11, 12, REPO), SHA, TREE))
        self.assertEqual(self.urls, before)
        self.urls.clear()
        self.deny(app.read, SCOPE, REPO, "d" * 40, ["src/main.py"])
        self.deny(app.check, SCOPE, REPO, "d" * 40)
        self.assertNotIn(FILES, self.urls)
        self.deny(app.read, SCOPE, REPO, SHA, ["symlink.py"])
        self.assertFalse(any("/git/blobs/" in url for url in self.urls))
        self.add("src/other.py", b"print('ok')\nAPI_KEY='synthetic-credential'\n")
        self.deny(app.read, SCOPE, REPO, SHA, ["src/other.py#L1-L1"])

    def test_withdrawal_repository_replacement_and_branch_change_discard_results(self):
        self.login()
        for target, changes in (
            (self.install, {"repository_selection": "all"}),
            (self.install, {"permissions": {**self.install["permissions"], "issues": "read"}}),
            (self.routes[REPOS], {"repositories": [], "total_count": 0}),
            (self.routes[ROOT], {"id": 31337}), (self.routes[HEAD]["commit"], {"sha": "e" * 40}),
        ):
            with patch.dict(target):
                def change(path, obj=target, fields=changes):
                    if "/git/blobs/" in path:
                        obj.update(fields)

                self.on_request = change
                self.urls.clear()
                self.deny(app.read, SCOPE, REPO, SHA, ["src/main.py"])
                self.assertEqual(self.urls.count(INSTALLS), 2)
                self.assertEqual(self.urls.count(ROOT + "/git/blobs/" + self.blob), 1)

    def test_inflight_disconnect_or_begin_stops_old_reads_without_fallback(self):
        for stop in (app.disconnect, app.begin):
            self.on_request = None
            self.login()
            self.urls.clear()
            self.on_request = lambda path, action=stop: action(SCOPE) if path == FILES else None
            self.deny(app.read, SCOPE, REPO, SHA, ["src/main.py"])
            self.assertEqual(self.urls[-1], FILES)
            self.deny(app.repositories, SCOPE)

    def test_pagination_never_follows_links_or_returns_partial_inconsistent_results(self):
        self.login()
        rows = [{"id": i + 1, "full_name": f"Synthetic/Repo{i:03}"} for i in range(101)]
        self.routes[REPOS] = {"total_count": 101, "repositories": rows[:100]}
        page2 = REPOS[:-1] + "2"
        self.routes[page2] = {"total_count": 101, "repositories": rows[100:]}
        self.assertEqual(app.repositories(SCOPE), [entry["full_name"] for entry in rows])
        self.assertEqual(self.urls, [INSTALLS, REPOS, page2] * 2)
        self.routes[page2]["total_count"] = 100
        self.deny(app.repositories, SCOPE)
        self.routes[REPOS]["total_count"] = 301
        self.deny(app.repositories, SCOPE)
        self.assertEqual(self.urls[-1], REPOS)

    def test_failed_or_redirected_api_reads_do_not_forward_credentials(self):
        self.login()
        for fault in (httpx.Response(302, headers={"Location": "https://unused.invalid/"}),
                      httpx.Response(200, headers={"Content-Length": "999999999"}, json=self.repo),
                      httpx.ConnectError(TOKEN), httpx.Response(401, text=REFRESH)):
            self.urls.clear()
            self.routes[INSTALLS] = fault
            self.deny(app.repositories, SCOPE)
            self.assertEqual(self.urls, [INSTALLS])
        self.deny(app.repositories, SCOPE)
        self.assertEqual(self.urls, [INSTALLS])
