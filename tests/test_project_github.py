"""Synthetic public repositories only. No network client leaves MockTransport."""
import base64
import hashlib
import unittest
from unittest.mock import patch

import httpx

from interview_forge.services import project_github as github

REPO = "Example/Widget"
HEAD = "a" * 40
TREE = "b" * 40
ROOT = f"/repos/{REPO}"
BRANCH_URL = ROOT + "/branches/release%2Fstable"
TREE_URL = ROOT + f"/git/trees/{TREE}?recursive=1"
HIDDEN = "synthetic-not-for-display"


class ProjectGithubTests(unittest.TestCase):
    def setUp(self):
        self.urls = []
        self.metadata = {"full_name": REPO.lower(), "default_branch": "release/stable",
                         "private": False, "visibility": "public"}
        self.head = {"name": "release/stable", "commit": {
            "sha": HEAD, "commit": {"tree": {"sha": TREE}, "author": {"name": HIDDEN}},
        }}
        self.tree = {"sha": TREE, "truncated": False, "tree": []}
        self.routes = {ROOT: self.metadata, BRANCH_URL: self.head, TREE_URL: self.tree}
        real_client = httpx.Client

        def client(**kwargs):
            self.assertIs(kwargs["trust_env"], False)
            self.assertIs(kwargs["follow_redirects"], False)
            return real_client(transport=httpx.MockTransport(self.receive), **kwargs)

        self.enterContext(patch.object(github.httpx, "Client", side_effect=client))

    def receive(self, request):
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.content, b"")
        self.assertEqual((request.url.scheme, request.url.host, request.url.port),
                         ("https", "api.github.com", None))
        self.assertFalse(request.url.userinfo)
        for header in ("authorization", "cookie", "proxy-authorization"):
            self.assertNotIn(header, request.headers)
        self.assertEqual(request.headers["accept-encoding"], "identity")
        self.assertTrue(all(0 < timeout <= 4 for timeout in request.extensions["timeout"].values()))
        url = request.url.raw_path.decode("ascii")
        self.urls.append(url)
        self.assertIn(url, self.routes)
        value = self.routes[url]
        if isinstance(value, Exception):
            raise value
        if isinstance(value, httpx.Response):
            return value
        return httpx.Response(200, json=value, headers={"Set-Cookie": "unused=synthetic; Path=/"})

    def add(self, path, content=b"sample\n", **changes):
        sha = hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()
        row = {"type": "blob", "mode": "100644", "size": len(content), "path": path, "sha": sha,
               "url": "https://unused.invalid/untrusted", **changes}
        self.tree["tree"].append(row)
        blob = {"sha": sha, "encoding": "base64", "size": len(content),
                "content": base64.encodebytes(content).decode("ascii")}
        self.routes[ROOT + "/git/blobs/" + sha] = blob
        return blob

    def rejected(self, function, *args):
        with self.assertRaises(ValueError) as caught:
            function(*args)
        message = str(caught.exception)
        self.assertRegex(message, r"[\u4e00-\u9fff]")
        self.assertNotIn(HIDDEN, message)
        self.assertNotIn(REPO, message)

    def test_public_hints_are_limited_to_the_returned_span_and_omit_literals(self):
        self.add("src/queue.py", b'if before < 8:\n    return flush()\n'
                 b'if depth >= limit:\n    # prose should stay local\n    return reject(task)\n'
                 b'if after == 7:\n    return finish()\n')
        self.add("tests/test_queue.py", b'def test_threshold():\n'
                 b'    item = "synthetic-not-for-display"\n'
                 b'    assert queue.size == 27\n    assert queue.cost >= 8\n')
        first, second = github.read(REPO, HEAD, ["src/queue.py#L3-L6", "tests/test_queue.py"])["sources"]
        self.assertEqual(first["review_notes"], [
            {"start": 3, "end": 5, "text": "公开实现分支：当depth不小于limit时，返回reject（task）。"}
        ])
        hint = second["review_notes"][0]
        self.assertNotIn(HIDDEN, hint["text"])
        self.assertNotIn("test_queue", hint["text"])
        self.assertIn("断言queue.size等于27", hint["text"])
        self.assertIn("断言queue.cost不小于8", hint["text"])
        self.assertEqual((hint["start"], hint["end"]), (1, 4))

    def test_default_branch_tree_and_line_citations(self):
        code = "标题\r\n\r\n    return 计算()\r\n最后一行\r\n".encode()
        blob = self.add("src/计算.py", code, mode="100755")
        self.add("tests/unit.py", b"assert result == 42\n")
        self.add("README.md", b"# Example\n")
        catalog = github.catalog(f"https://github.com/{REPO}/")
        self.assertEqual(self.urls, [ROOT, BRANCH_URL, TREE_URL])
        self.assertEqual(catalog, {
            "repo": REPO, "sha": HEAD, "truncated": False,
            "files": [{"path": "src/计算.py", "kind": "code", "size": len(code)},
                      {"path": "tests/unit.py", "kind": "test", "size": 20},
                      {"path": "README.md", "kind": "doc", "size": 10}],
        })
        selected = github.read(REPO, HEAD, ["tests/unit.py", "src/计算.py#L2-L3", "README.md#L1"])
        self.assertEqual(self.urls[3:6], [ROOT, BRANCH_URL, TREE_URL])
        self.assertEqual(len(self.urls), 9)
        self.assertEqual(self.urls[7], ROOT + "/git/blobs/" + blob["sha"])
        self.assertEqual(selected, {"repo": REPO, "sha": HEAD, "sources": [
            {"path": "tests/unit.py", "start": 1, "end": 1, "kind": "test", "text": "assert result == 42"},
            {"path": "src/计算.py", "start": 2, "end": 3, "kind": "code", "text": "\n    return 计算()"},
            {"path": "README.md", "start": 1, "end": 1, "kind": "doc", "text": "# Example"},
        ]})

    def test_invalid_inputs_never_connect(self):
        for repo in (None, {}, "a/b?token=x", "a/..", "../x", "a/b#main", "a/b/tree/main", "a\\b",
                     "https://github.com:443/a/b", "http://github.com/a/b", "https://github.com@invalid.test/a/b",
                     "https://github.com.evil.invalid/a/b", "//github.com/a/b", "a/%2e%2e", "a/b\n",
                     "a" * 40 + "/b", "a/" + "b" * 101):
            self.rejected(github.catalog, repo)
        for sha in (None, "HEAD", HEAD[:-1], "z" * 40, HEAD + "/"):
            self.rejected(github.read, REPO, sha, ["file.py"])
        for paths in (None, "file.py", [], [None], ["a.py"] * 5, ["a.py", "a.py#L2"],
                      ["../a.py"], ["x\\.git\\x.py"], ["/key.py"], ["a.py#L0"], ["a.py#L2-L1"],
                      ["a.py#L1-L81"], ["a.py#L1-2"], ["a.py#L2\n"], ["x" * 240 + ".py"]):
            self.rejected(github.read, REPO, HEAD, paths)
        self.assertEqual(self.urls, [])

    def test_tree_screening_and_git_modes(self):
        for path in (".hidden.py", "src/.local/data.md", "a/../b.py", "a//b.py", "a\\b.py", "a\u202eb.py",
                     "a#L7.py", "a%2fb.py", "secrets/a.md", "src/credentials.py", "env.prod.js",
                     "id_rsa.txt", "server.pem.txt", "src/api-key.js", "docs/passwords.txt",
                     "node_modules/lib/a.js", "vendor/x.c", "x/dist/app.js", "test/generated/api.go",
                     "data.lock.js", "web/a.min.js", "src/schema.pb.go", "client_pb2.py", "file.d.ts",
                     "archive.zip", "test.png", "core.dll", "lib.jar", "settings.json"):
            self.add(path)
        for name, fields in (("link", {"mode": "120000"}), ("repo", {"mode": "160000", "type": "commit"}),
                             ("tree", {"type": "tree"}), ("unknown", {"mode": None}),
                             ("huge", {"size": github.MAX_FILE_BYTES + 1}), ("empty", {"size": 0}),
                             ("bad", {"size": True})):
            self.add(name + ".py", **fields)
        for name in ("parse_test.go", "app.spec.tsx", "CartTest.java", "test_cart.py"):
            self.add(name)
        files = github.catalog(REPO)["files"]
        self.assertEqual([(f["path"], f["kind"]) for f in files], [
            ("CartTest.java", "test"), ("app.spec.tsx", "test"), ("parse_test.go", "test"),
            ("test_cart.py", "test"),
        ])
        self.rejected(github.read, REPO, HEAD, ["CartTest.java", "link.py"])
        self.assertEqual(self.urls, [ROOT, BRANCH_URL, TREE_URL] * 2)

    def test_truncation_is_visible_and_the_cap_also_applies_to_read(self):
        self.add("README.md")
        self.tree["truncated"] = True
        result = github.catalog(REPO)
        self.assertTrue(result["truncated"])
        self.assertEqual([f["path"] for f in result["files"]], ["README.md"])
        self.tree["truncated"] = False
        for i in range(github.MAX_FILES):
            self.add(f"src/a{i:03}.py")
        self.add("tests/unit.py")
        result = github.catalog(REPO)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["files"]), github.MAX_FILES)
        self.assertEqual({f["kind"] for f in result["files"]}, {"test", "doc", "code"})
        self.tree["tree"].reverse()
        self.assertEqual(github.catalog(REPO), result)
        self.rejected(github.read, REPO, HEAD, ["src/a119.py"])
        self.assertFalse(any("/git/blobs/" in url for url in self.urls))

    def test_four_files_use_only_seven_requests_and_regular_names_are_allowed(self):
        paths = ["task-distribution.py", "flask-integration.md", "router.ts", "tests/queue.go"]
        for path in paths:
            self.add(path, f"# {path}\n".encode())
        result = github.read(REPO, HEAD, paths)
        self.assertEqual([source["path"] for source in result["sources"]], paths)
        self.assertEqual(len(self.urls), 7)
        self.assertEqual(len(set(self.urls)), 7)

    def test_second_step_rechecks_public_visibility_head_and_allowlist(self):
        self.add("main.py")
        listed = github.catalog(REPO)
        for field, value in (("private", True), ("private", 0), ("visibility", "internal"), ("visibility", None),
                             ("full_name", "Another/Widget")):
            with patch.dict(self.metadata, {field: value}):
                self.rejected(github.read, REPO, listed["sha"], ["main.py"])
                self.assertEqual(self.urls[-1], ROOT)
        with patch.dict(self.head["commit"], sha="c" * 40):
            self.rejected(github.read, REPO, listed["sha"], ["main.py"])
            self.assertEqual(self.urls[-1], BRANCH_URL)
        self.rejected(github.read, REPO, HEAD, ["main.py", "missing.py"])
        self.rejected(github.read, REPO, HEAD, ["MAIN.py"])
        self.assertFalse(any("/git/blobs/" in url for url in self.urls))

    def test_malformed_or_ambiguous_git_objects_are_rejected(self):
        blob = self.add("main.py")
        for obj, values in (
            (self.metadata, {"default_branch": ".."}), (self.head, {"name": "different"}),
            (self.head, {"commit": []}), (self.head["commit"], {"sha": "short"}),
            (self.tree, {"sha": HEAD}), (self.tree, {"tree": self.tree["tree"] * 2}),
            (self.tree, {"truncated": "false"}), (self.tree["tree"][0], {"sha": "../x"}),
            (blob, {"encoding": "text"}), (blob, {"content": "%%%"}), (blob, {"sha": HEAD}),
            (blob, {"size": 10}), (blob, {"content": base64.b64encode(b"change\n").decode()}),
        ):
            with patch.dict(obj, values):
                self.rejected(github.read, REPO, HEAD, ["main.py"])

    def test_sensitive_or_binary_content_rejects_the_whole_selection(self):
        self.add("ok.py")
        for i, suffix in enumerate((
            b"\x00", b"\xff", b"\x1b[31m", b"-----BEGIN OPENSSH PRIVATE KEY-----",
            b"ghp_" + b"x" * 30, b"API_KEY = '" + HIDDEN.encode() + b"'", b"Bearer " + HIDDEN.encode(),
            "pass\u200bword = 'example'".encode(), b"https://user:fakepass@unused.invalid",
            b"// Code generated by a compiler. DO NOT EDIT.", b"# This file is auto-generated.",
            b"sk-" + b"z" * 24,
        )):
            name = f"example{i}.py"
            self.add(name, b"print('synthetic')\n" + suffix)
            self.rejected(github.read, REPO, HEAD, ["ok.py", name + "#L1-L1"])
        self.add("large.txt", b"version https://git-lfs.github.com/spec/v1\n")
        self.rejected(github.read, REPO, HEAD, ["large.txt"])

    def test_whole_lines_only_and_explicit_positions_must_fit(self):
        self.add("long.py", b"x\n" * 120)
        self.add("unicode.md", ("汉" * 2999 + "\nend").encode())
        self.add("line.py", b"x" * 3001)
        self.add("tail.py", b"\nlast\n")
        result = github.read(REPO, HEAD, ["long.py#L5", "unicode.md", "tail.py#L2"])
        first, second, tail = result["sources"]
        self.assertEqual((first["start"], first["end"], first["text"]), (5, 84, "\n".join(["x"] * 80)))
        self.assertEqual((second["end"], second["text"]), (1, "汉" * 2999))
        self.assertEqual((tail["start"], tail["end"], tail["text"]), (2, 2, "last"))
        for path in ("tail.py#L3", "tail.py#L1-L1", "tail.py#L2-L3", "unicode.md#L1-L2", "line.py"):
            self.rejected(github.read, REPO, HEAD, [path])

    def test_public_transport_failures_are_distinct_from_permission_or_content_errors(self):
        for response, expected in (
            (httpx.Response(403, text=HIDDEN), ValueError),
            (httpx.Response(403, headers={"X-RateLimit-Remaining": "0"}), github.PublicReadLimited),
            (httpx.Response(429, text=HIDDEN), github.PublicReadLimited),
            (httpx.Response(502, text=HIDDEN), github.PublicReadUnavailable),
            (httpx.ReadTimeout(HIDDEN), github.PublicReadUnavailable),
        ):
            with self.subTest(expected=expected):
                self.urls.clear()
                self.routes[ROOT] = response
                with self.assertRaises(ValueError) as caught:
                    github.catalog(REPO)
                self.assertIs(type(caught.exception), expected)
                self.assertNotIn(HIDDEN, str(caught.exception))
                self.assertEqual(self.urls, [ROOT])

    def test_redirects_errors_and_stream_limits_do_not_retry_or_echo(self):
        for response in (
            httpx.Response(302, headers={"Location": "https://unused.invalid/" + HIDDEN}),
            httpx.Response(403, text=HIDDEN), httpx.Response(429, text=HIDDEN), httpx.Response(503, text=HIDDEN),
            httpx.Response(200, content=HIDDEN.encode()), httpx.Response(200, content=b"\xff"),
            httpx.Response(200, headers={"Content-Length": "999999999"}, json=self.metadata),
            httpx.Response(200, headers={"Content-Length": "1"}, json=self.metadata),
            httpx.Response(200, stream=httpx.ByteStream(b" " * (128 * 1024) + b"{}")),
            httpx.ReadTimeout(HIDDEN), httpx.ConnectError(HIDDEN),
        ):
            self.urls.clear()
            self.routes[ROOT] = response
            self.rejected(github.catalog, REPO)
            self.assertEqual(self.urls, [ROOT])
        self.routes[ROOT] = self.metadata
        self.urls.clear()
        with patch.object(github, "time") as clock:
            clock.monotonic.side_effect = [0, 0, 16]
            self.rejected(github.catalog, REPO)
        self.assertEqual(self.urls, [ROOT])
