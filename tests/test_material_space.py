"""Real in-process routers and temporary, owner-bound SQLite databases only."""

import asyncio
import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import patch
from urllib.parse import quote
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from interview_forge.ai.errors import AIServiceError
from interview_forge.api.routers import documents
from interview_forge.api.routers import material_space as routes
from interview_forge.core import default_runtime
from interview_forge.core.runtime import server_runtime
from interview_forge.services import auth, study
from interview_forge.services import material_space as space
from interview_forge.services import personal_documents as docs

API = "/api/chat/space"
DOCUMENTS = "/api/chat/documents"
ORIGIN = "http://testserver"
PDF = b"%PDF-1.7\n%\xff\xee\xbb\n1 0 obj\n<</Subtype/Image>>\nendobj\n%%EOF\r\n"


def pair(item):
    return {k: item[k] for k in ("id", "revision")}


class SpaceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, IF_SHARED_RUNTIME="0"))
        self.enterContext(patch.object(server_runtime, "_provider", lambda: default_runtime))
        self.enterContext(patch.object(server_runtime, "_values", {}))
        self.enterContext(patch.multiple(
            default_runtime, AUTH_DB_PATH=self.root / "auth.db", USERS_DIR=self.root / "users",
            _AUTH_READY=False, _LAST_SESSION_PURGE=0.0,
        ))
        app = FastAPI()
        app.include_router(routes.router)
        app.include_router(documents.router)
        self.http = self.enterContext(TestClient(app, headers={"Origin": ORIGIN}))
        self.user = auth.create_user("SyntheticSpace", "test-only-password")
        self.cookie = auth.create_session(self.user["id"])
        self.http.cookies.set("forge_session", self.cookie)
        self.path = auth.user_db_path(self.user["username"])
        self.assertTrue(self.path.is_relative_to(self.root))
        self.initial = self.listing()
        self.scope = self.initial["scope"]

    def listing(self):
        result = self.http.get(API)
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result.headers["cache-control"])
        self.assertEqual(result.headers["x-content-type-options"], "nosniff")
        return result.json()

    def headers(self, name="样本.txt", **extra):
        return {"content-type": "application/octet-stream", "x-space-name": quote(name, safe=""),
                "x-space-scope": self.scope, "x-space-consent": "1", **extra}

    def put(self, payload, name="样本.txt", expected=200, **target):
        headers = self.headers(name, **{"x-space-" + k: v for k, v in target.items()})
        r = self.http.post(API, content=payload, headers=headers)
        self.assertEqual(r.status_code, expected, r.status_code)
        self.assertIn("no-store", r.headers["cache-control"])
        return r.json()

    def op(self, action, item, expected=200, **fields):
        r = self.http.post(API, json={"op": action, "scope": self.scope, **pair(item), **fields})
        self.assertEqual(r.status_code, expected, r.status_code)
        self.assertIn("no-store", r.headers["cache-control"])
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")
        return r

    def text(self, op="save", expected=200, **fields):
        r = self.http.post(DOCUMENTS, json={"op": op, "scope": self.scope, **fields})
        self.assertEqual(r.status_code, expected, r.status_code)
        return r.json()

    def test_attachment_roundtrip_revisions_and_independent_search(self):
        self.assertEqual(self.initial, {"scope": self.scope, "files": [], "quota": {
            "used_bytes": 0, "file_bytes": 0, "text_bytes": 0, "limit_bytes": 100 * 1024**2,
        }})
        self.assertEqual(self.http.get(DOCUMENTS).json(), {"scope": self.scope, "documents": []})
        name = "温度 A+B (30%).MD"
        original = "\ufeff# 实验\r\n仅原件可见 🏷\r\n".encode()
        result = self.put(original, name)
        item, = result["files"]
        self.assertEqual(set(item), {"id", "revision", "name", "size_bytes", "created_at", "kind"})
        self.assertEqual((item["name"], item["kind"], item["size_bytes"]), (name, "md", len(original)))
        self.assertEqual(datetime.fromisoformat(item["created_at"]).utcoffset(), timedelta(0))
        self.assertNotEqual(item["id"], item["revision"])
        self.assertTrue(all(UUID(v).version == 4 for v in pair(item).values()))
        self.assertEqual(result, self.listing())
        self.assertNotIn("仅原件可见", str(result))
        response = self.op("download", item)
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(response.content, original)
        self.assertEqual(response.headers["content-type"], "application/octet-stream")
        self.assertEqual(response.headers["content-disposition"], "attachment; filename*=UTF-8''" + quote(name))
        self.assertEqual(self.http.get(DOCUMENTS).json()["documents"], [])
        self.text("search", expected=409, query="", allow=[pair(item)])
        self.text("grant", expected=409, consent=True, **pair(item))
        current, = self.put(PDF, "扫描.pdf", **pair(item))["files"]
        self.assertEqual((current["id"], current["created_at"]), (item["id"], item["created_at"]))
        self.assertNotEqual(current["revision"], item["revision"])
        self.assertEqual(self.op("download", current).content, PDF)
        self.assertEqual(self.listing()["quota"]["file_bytes"], len(PDF))
        self.op("download", item, 409)
        self.op("drop", item, 409)
        self.put(b"stale", expected=409, **pair(item))
        self.assertEqual(self.op("drop", current).json(), self.initial)
        self.op("download", current, 409)
        self.assertNotIn(original, self.path.read_bytes())
        self.assertNotIn(PDF, self.path.read_bytes())

    def test_combined_byte_quota_and_replacements_are_atomic(self):
        fields = {"consent": True, "kind": "txt", "title": "正文", "pages": [{"page": 1, "text": "甲\r\n乙\n\n丙"}]}
        stored = len("甲\n乙丙".encode())
        with patch.object(docs, "USER_STORAGE_BYTES", stored + 3):
            file, = self.put(b"xyz")["files"]
            text, = self.text(**fields)["documents"]
            self.assertEqual(text["size_bytes"], stored)
            self.assertEqual(self.listing()["quota"], {
                "text_bytes": stored, "file_bytes": 3, "limit_bytes": stored + 3, "used_bytes": stored + 3,
            })
            self.put(b"!", expected=413)
            self.put(b"xxxx", expected=413, **pair(file))
            self.assertEqual(self.op("download", file).content, b"xyz")
            granted, = self.text("grant", consent=True, **pair(text))["documents"]
            longer = {**fields, "pages": [{"page": 1, "text": "XYZ" * 4}]}
            self.text(expected=413, **longer, **pair(granted))
            self.assertEqual(self.http.get(DOCUMENTS).json()["documents"], [granted])
            self.assertEqual(len(self.text("search", allow=[pair(granted)], query="乙")["hits"]), 1)
            smaller, = self.put(b"1", **pair(file))["files"]
            newer, = self.text(**longer, **pair(granted))["documents"]
            self.assertEqual(newer["size_bytes"], 12)
            self.assertFalse(newer["enabled"])
            self.text("drop", **pair(newer))
            self.assertEqual(self.listing()["quota"]["used_bytes"], 1)
            self.assertEqual(self.op("download", smaller).content, b"1")

    def test_live_role_demotion_closes_old_permit_without_blocking_cleanup(self):
        with closing(auth.connect_auth()) as gate:
            gate.execute("UPDATE users SET role='admin' WHERE id=?", (self.user["id"],))
            self.assertEqual(self.listing()["quota"]["limit_bytes"], 1024**3)
            file, = self.put(b"already-stored")["files"]
            permit = space.prepare_upload({**self.user, "role": "admin"}, self.cookie, self.scope, "a.md", "1", {})
            gate.execute("UPDATE users SET role='user' WHERE id=?", (self.user["id"],))
        self.assertEqual(self.listing()["quota"]["limit_bytes"], 100 * 1024**2)
        with patch.object(docs, "USER_STORAGE_BYTES", 5):
            with self.assertRaises(AIServiceError) as denied:
                space.upload(permit, b"a")
            self.assertEqual(denied.exception.status, 413)
            self.put(b"123456", expected=413, **pair(file))
            self.text(expected=413, consent=True, kind="txt", title="资料", pages=[{"page": 1, "text": "a"}])
            self.assertEqual(self.op("download", file).content, b"already-stored")
            self.assertEqual(self.op("drop", file).json()["quota"]["used_bytes"], 0)

    def test_concurrent_text_and_file_share_one_limit_and_replacements_have_one_winner(self):
        barrier = Barrier(2)
        permit = space.prepare_upload(self.user, self.cookie, self.scope, "race.txt", "1", {})

        def write(operation):
            barrier.wait(timeout=5)
            try:
                operation()
                return 200
            except AIServiceError as error:
                return error.status

        def save_text():
            docs.manage(self.user, self.cookie, {"scope": self.scope, "op": "save", "title": "race",
                        "kind": "txt", "pages": [{"page": 1, "text": "资料"}], "consent": True})

        with ThreadPoolExecutor(max_workers=2) as pool:
            with patch.object(docs, "USER_STORAGE_BYTES", 10):
                self.assertCountEqual(pool.map(write, [save_text, lambda: space.upload(permit, b"123456")]), [200, 413])
                self.assertEqual(self.listing()["quota"]["used_bytes"], 6)
            file = self.put(b"before", "first.md")["files"][0]
            change = space.prepare_upload(self.user, self.cookie, self.scope, "after.md", "1", pair(file))
            self.assertCountEqual(pool.map(write, [lambda: space.upload(change, b"first"),
                                                   lambda: space.upload(change, b"other")]), [200, 409])
            self.op("download", file, 409)

    def test_origin_consent_shape_and_names_fail_before_storage(self):
        for headers in ({"origin": "http://testserver:9000"}, {"sec-fetch-site": "cross-site"},
                        {"sec-fetch-site": "same-site"}, {"origin": "null"}):
            self.assertEqual(self.http.get(API, headers=headers).status_code, 403)
            self.assertEqual(self.http.post(API, headers={**self.headers(), **headers}, content=b"x").status_code, 403)
        self.assertEqual(self.http.get(API + "?name=anything").status_code, 403)
        self.assertEqual(self.http.post(API + "?id=x", content=b"x", headers=self.headers()).status_code, 403)
        self.assertEqual(self.http.post(API, content=b"x", headers={"content-type": "text/plain"}).status_code, 415)
        for bad in ("../note.txt", "A\\file.pdf", "A／file.txt", "aux.md", "CLOCK:note.md", ".txt", "\0.md",
                    "\r\nX-Injected: 1.md", "note\u202etxt.md", "Ａ：.md", "a.exe", "x.pdf.html", "x.txt ",
                    "a" * 252 + ".txt"):
            self.put(b"no", bad, expected=400)
        for extra in ({"x-space-name": "bad%ff.txt"}, {"x-space-name": "bad%ZZ.txt"},
                      {"x-space-id": str(UUID(int=1))}, {"x-space-revision": "extra"},
                      {"x-space-role": "admin"}, {"x-space-size": "1"}, {"content-encoding": "gzip"}):
            self.assertEqual(self.http.post(API, headers=self.headers(**extra), content=b"x").status_code, 400)
        for field in ("x-space-consent", "x-space-name", "x-space-scope", "content-type"):
            headers = self.headers()
            value = headers.pop(field)
            self.assertIn(self.http.post(API, headers=headers, content=b"x").status_code, (400, 403))
            duplicated = [*headers.items(), (field, value), (field, value)]
            self.assertEqual(self.http.post(API, headers=duplicated, content=b"x").status_code, 400)
        for data, name in ((b"bad", "fake.pdf"), (b"%PDF-1.4\ntruncated", "fake.pdf"),
                           (b"\xff", "not-utf8.txt"), (b"n\0o", "zero.md"), (b"", "empty.md"),
                           (b"%PDF-1.4\n%%EOF", "pdf.txt")):
            self.put(data, name, expected=400)
        for body in (None, [], {"op": "drop"}, {"op": "search", "scope": self.scope}):
            self.assertEqual(self.http.post(API, json=body).status_code, 400)
        self.assertEqual(self.listing(), self.initial)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertFalse(docs.files_exist(db))

    def test_real_size_limit_and_early_rejection(self):
        limit = 10 * 1024**2
        self.assertEqual(space.MAX_UPLOAD_BYTES, limit)
        self.put(b"a" * (limit + 1), expected=413)
        file, = self.put(b"a" * limit)["files"]
        self.assertEqual(file["size_bytes"], limit)
        self.assertEqual(len(self.op("download", file).content), limit)
        self.put(b"x", expected=403, consent="0")
        for body in ({"size_bytes": 1}, {"role": "admin"}, {"op": "preview"}, {"id": [file["id"]]}):
            self.op("drop", file, 400, **body)
        duplicate = '{"op":"download",' + json.dumps({"op": "drop", "scope": self.scope, **pair(file)})[1:]
        self.assertEqual(self.http.post(API, content=duplicate, headers={"content-type": "application/json"}).status_code, 400)
        self.assertEqual(self.listing()["files"], [file])

    def test_wrong_session_owner_or_db_tag_cannot_read_replace_or_drop(self):
        item, = self.put(b"source-marker")["files"]
        other = auth.create_user("SyntheticSpaceB", "second-password")
        for owner in (self.user, other):
            self.http.cookies.set("forge_session", auth.create_session(owner["id"]))
            self.op("download", item, 403)
            self.op("drop", item, 403)
            self.put(b"no", expected=403, **pair(item))
        self.scope = self.listing()["scope"]
        self.assertEqual(self.listing()["files"], [])
        self.op("download", item, 409)
        self.op("drop", item, 409)
        self.put(b"no", expected=409, **pair(item))
        with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(auth.user_db_path(other["username"]))) as dest:
            source.backup(dest)
        self.assertEqual(self.http.get(API).status_code, 403)
        self.op("download", item, 403)
        self.put(b"no", expected=403)
        self.http.cookies.clear()
        self.assertEqual(self.http.get(API).status_code, 401)
        self.op("download", item, 401)
        self.assertEqual(space.manage(self.user, self.cookie)["files"], [item])

    def test_export_contains_neither_metadata_nor_blob_and_never_enrolls_for_search(self):
        marker = b"SYNTHETIC-PRIVATE-CONTENT"
        file, = self.put(marker, "archive-only.md")["files"]
        with closing(auth.connect_auth()) as db:
            self.assertNotIn(file["id"], "\n".join(db.iterdump()))
        with closing(sqlite3.connect(self.path)) as db:
            before = db.execute("PRAGMA data_version").fetchone()
            self.assertEqual({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")},
                             {"if_learning_owner", "personal_files"})
            self.listing()
            self.op("download", file)
            self.assertEqual(db.execute("PRAGMA data_version").fetchone(), before)
        for include_text in (False, True):
            if include_text:
                self.text(consent=True, kind="txt", title="private-title", pages=[{"page": 1, "text": "private-text"}])
            snapshot = study.export_database_snapshot(self.path)
            for token in (marker, file["name"].encode(), file["id"].encode(), file["revision"].encode(),
                          b"personal_files", b"personal_documents", b"private-title", b"private-text"):
                self.assertNotIn(token, snapshot)
            self.assertEqual(self.op("download", file).content, marker)

    def test_login_rechecked_after_read_and_before_write(self):
        file, = self.put(b"must-not-escape")["files"]
        permit = space.prepare_upload(self.user, self.cookie, self.scope, "after.txt", "1", pair(file))
        current = space._current

        def revoke(db, ref):
            result = current(db, ref)
            auth.destroy_session(self.cookie)
            return result

        with patch.object(space, "_current", side_effect=revoke):
            self.assertNotIn(b"must-not-escape", self.op("download", file, 401).content)
        with self.assertRaises(AIServiceError) as error:
            space.upload(permit, b"after")
        self.assertEqual(error.exception.status, 401)
        self.assertEqual(space.manage(self.user, auth.create_session(self.user["id"]))["files"], [file])

    def test_download_does_not_return_a_concurrently_replaced_original(self):
        file, = self.put(b"old-version")["files"]
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        current = space._current
        permit = space.prepare_upload(self.user, self.cookie, self.scope, "new.txt", "1", pair(file))

        def replace_during_read(db, ref):
            result = current(db, ref)
            with patch.object(space, "_current", current):
                space.upload(permit, b"new-version")
            return result

        with patch.object(space, "_current", side_effect=replace_during_read):
            self.assertNotIn(b"old-version", self.op("download", file, 409).content)
        updated, = self.listing()["files"]
        self.assertEqual(self.op("download", updated).content, b"new-version")

    def test_disconnect_lengths_and_cancellation_rollback(self):
        async def send(length, messages, **extra):
            headers = {"host": "testserver", "origin": ORIGIN, "cookie": "forge_session=" + self.cookie,
                       **self.headers(), "content-length": str(length), **extra}

            async def receive():
                if not messages:
                    await asyncio.Future()
                return messages.pop(0)

            request = Request({"type": "http", "scheme": "http", "method": "POST", "path": API,
                               "headers": [(k.encode(), v.encode()) for k, v in headers.items()]}, receive)
            return (await asyncio.wait_for(routes.material_space(request), 5)).status_code

        chunk = {"type": "http.request", "body": b"part"}
        disconnected = {"type": "http.disconnect"}
        self.assertEqual(asyncio.run(send(8, [{**chunk, "more_body": True}, disconnected])), 400)
        self.assertEqual(asyncio.run(send(8, [chunk])), 400)
        self.assertEqual(asyncio.run(send(3, [chunk])), 400)
        self.assertEqual(asyncio.run(send(4, [chunk, disconnected])), 400)
        self.assertEqual(asyncio.run(send(4, [], **{"transfer-encoding": "chunked"})), 400)
        self.assertEqual(asyncio.run(send(4, [], **{"x-space-scope": "wrong"})), 403)
        self.assertEqual(asyncio.run(send(space.MAX_UPLOAD_BYTES + 1, [])), 413)
        self.assertEqual(self.listing(), self.initial)
        item, = self.put(b"before")["files"]
        permit = space.prepare_upload(self.user, self.cookie, self.scope, "after.txt", "1", pair(item))
        event = Event()
        listing = space._listing

        def cancel_after_sql(*args):
            event.set()
            return listing(*args)

        with patch.object(space, "_listing", side_effect=cancel_after_sql):
            with self.assertRaises(AIServiceError):
                space.upload(permit, b"after", cancelled=event)
            event.clear()
            with self.assertRaises(AIServiceError):
                space.manage(self.user, self.cookie, {"scope": self.scope, "op": "drop", **pair(item)}, cancelled=event)
        self.assertEqual(self.op("download", item).content, b"before")
