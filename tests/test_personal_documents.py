"""Exercise only temporary, independently bound learning databases and synthetic text."""
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import UUID

from interview_forge.ai.chat.project_context import Login
from interview_forge.ai.errors import AIServiceError
from interview_forge.core import default_runtime
from interview_forge.core.runtime import server_runtime
from interview_forge.services import auth, study
from interview_forge.services import personal_documents as docs


def pair(document):
    return {k: document[k] for k in ("id", "revision")}


def reference(hit):
    return {k: hit[k] for k in ("id", "revision", "page", "start", "end")}


def material(title="合成资料", text="第一段材料"):
    return {"consent": True, "title": title, "kind": "txt", "pages": [{"page": 1, "text": text}]}


class PersonalDocumentTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, IF_SHARED_RUNTIME="0"))
        self.enterContext(patch.object(server_runtime, "_provider", lambda: default_runtime))
        self.enterContext(patch.object(server_runtime, "_values", {}))
        self.enterContext(patch.multiple(
            default_runtime, AUTH_DB_PATH=self.root / "auth.db", USERS_DIR=self.root / "users",
            _AUTH_READY=False, _LAST_SESSION_PURGE=0.0,
        ))
        self.user = auth.create_user("SyntheticDocsA", "synthetic-pass")
        self.owner = self.user["id"]
        self.token = auth.create_session(self.owner)
        self.path = auth.user_db_path(self.user["username"])
        self.assertTrue(self.path.is_relative_to(self.root))
        self.scope = Login.current(self.user, self.token).scope
        self.assertEqual(self.listing(), {"scope": self.scope, "documents": []})

    def listing(self):
        return docs.manage(self.user, self.token, None)

    def post(self, op, **fields):
        return docs.manage(self.user, self.token, {"scope": self.scope, "op": op, **fields})

    def save(self, **fields):
        result = self.post("save", **{**material(), **fields})
        return next(d for d in result["documents"] if d["id"] == result["saved"])

    def grant(self, document):
        result = self.post("grant", **pair(document), consent=True)
        return next(d for d in result["documents"] if d["id"] == document["id"])

    def hits(self, *documents, query=""):
        return self.post("search", allow=[pair(d) for d in documents], query=query)["hits"]

    def verify(self, *refs):
        return docs.verify(self.user, self.token, list(refs))

    def test_plain_text_validation_and_explicit_consent_before_persistence(self):
        fields = material()
        for bad in (
            {}, {"op": "save", **fields}, {"scope": None, "op": "save", **fields},
            {"scope": self.scope, "op": "rename", **fields},
            *({"scope": self.scope, "op": "save", **fields, **override} for override in (
                {"consent": 1}, {"consent": False}, {"consent": "true"}, {"kind": "docx"},
                {"title": "../private"}, {"title": "a\nb"}, {"title": " "}, {"title": "字" * 101},
                {"title": "姓名：合成样本"}, {"raw": "payload"}, {"enabled": True}, {"id": "not-a-uuid"},
                {"pages": []}, {"pages": [{"page": True, "text": "a"}]},
                {"pages": [{"page": 1, "text": "a", "raw": "b"}]},
                {"pages": [{"page": p, "text": "a"} for p in (1, 1)]},
                {"pages": [{"page": p, "text": "a"} for p in (3, 2)]},
                {"pages": [{"page": p, "text": "a"} for p in range(1, 62)]},
                {"pages": [{"page": 1, "text": "字" * 120000}, {"page": 2, "text": "x"}]},
                {"pages": [{"page": 1, "text": "API_KEY:"}, {"page": 2, "text": "never-print-me"}]},
            )),
        ):
            with self.assertRaises((ValueError, AIServiceError)):
                docs.manage(self.user, self.token, bad)
        for text in (b"binary", "", "\n ", "\x00", "pass\u200bword", "\ud800", "证件 13800000000",
                     "nobody@example.invalid", "密码：合成凭据", "sk-" + "s" * 30, "token=a",
                     "微信号 | 合成名字", "学号\n合成样例", "API‑KEY: q", "123-456-7890",
                     "-----BEGIN PRIVATE KEY-----", "<script>run()</script>", "[x](javascript:run())",
                     "<a href='run'>x</a>", "data:application/pdf;base64,AAAA", "%PDF-1.7"):
            with self.assertRaises(ValueError) as error:
                self.save(pages=[{"page": 1, "text": text}])
            self.assertNotIn("example.invalid", str(error.exception))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'personal_doc%'").fetchone())

    def test_actual_page_lines_no_text_in_list_or_auth_and_read_only_gate(self):
        book = self.save(kind="pdf", pages=[
            {"page": 2, "text": "\r\n    Queue 校验\r\n第二行限流\r\n\r\n附记"},
            {"page": 7, "text": "\n\n另一页限流"},
        ])
        stored = ("    Queue 校验\n第二行限流", "附记", "另一页限流")
        self.assertEqual(book, {**pair(book), "title": "合成资料", "version": 1, "kind": "pdf",
                                "size_bytes": sum(len(s.encode()) for s in stored),
                                "pages": 2, "enabled": False})
        self.assertEqual([UUID(book[k]).version for k in ("id", "revision")], [4, 4])
        with self.assertRaises(AIServiceError):
            self.hits(book)
        for extra in ({}, {"consent": 1}, {"consent": False}, {"consent": True, "text": "extra"}):
            with self.assertRaises((AIServiceError, ValueError)):
                self.post("grant", **pair(book), **extra)
        granted = self.grant(book)
        self.assertTrue(granted["enabled"])
        self.assertNotEqual(granted["revision"], book["revision"])
        self.assertEqual(self.listing(), {"scope": self.scope, "documents": [granted]})
        first = {**pair(granted), "page": 2, "start": 2, "end": 3, "text": "    Queue 校验\n第二行限流"}
        last = {**pair(granted), "page": 7, "start": 3, "end": 3, "text": "另一页限流"}
        self.assertEqual(self.hits(granted, query="QUEUE 限流"), [first, last])
        self.assertEqual(self.hits(granted, query="queue"), [first])
        self.assertEqual(self.hits(granted, query="另一页"), [last])
        self.assertEqual(self.hits(granted, query="未提及"), [])
        refs = [reference(first), reference(last)]
        self.assertIsNone(self.verify(*refs))
        with closing(auth.connect_auth()) as gate, closing(sqlite3.connect(self.path)) as observer:
            self.assertNotIn("Queue 校验", "\n".join(gate.iterdump()))
            before = observer.execute("PRAGMA data_version").fetchone()
            gate.execute("BEGIN IMMEDIATE")
            with patch.object(docs, "connect_auth", side_effect=AssertionError("reuse caller's gate")):
                self.assertIsNone(docs.verify_current(self.owner, refs, gate))
                for field, value in (("page", 1), ("start", 1), ("end", 4), ("revision", book["revision"])):
                    with self.assertRaises(AIServiceError):
                        docs.verify_current(self.owner, [refs[1], {**refs[0], field: value}], gate)
            self.assertTrue(gate.in_transaction)
            gate.rollback()
            with self.assertRaises(ValueError):
                docs.verify_current(self.owner, refs, gate)
            self.assertEqual(before, observer.execute("PRAGMA data_version").fetchone())
        for invalid in ([], [first], [refs[0]] * 2, [{**refs[0], "page": True}], [{**refs[0], "end": 1}]):
            with self.assertRaises(ValueError):
                self.verify(*invalid)
        with self.assertRaises(ValueError):
            docs.verify_current(self.owner, refs, None)

    def test_study_snapshot_excludes_entire_library_and_preserves_original(self):
        with closing(server_runtime.connect(self.path)) as db, db:
            db.execute("CREATE TABLE synthetic_control(value TEXT)")
            db.execute("INSERT INTO synthetic_control VALUES ('include-this')")
        book = self.grant(self.save(**material("Synthetic Exclusive Title", "Synthetic Exclusive Content")))
        copy = study.export_database_snapshot(self.path)
        for marker in ("personal_document_pages", "personal_documents", book["id"], book["revision"],
                       "Synthetic Exclusive Title", "Synthetic Exclusive Content"):
            self.assertNotIn(marker.encode(), copy)
        exported = self.root / "exported.db"
        exported.write_bytes(copy)
        with closing(sqlite3.connect(exported)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("SELECT value FROM synthetic_control").fetchone()[0], "include-this")
        self.assertEqual(self.hits(book)[0]["text"], "Synthetic Exclusive Content")

    def test_search_allowlist_long_line_limits_and_no_partial_results(self):
        line = "甲" * 119997 + "xyz"
        large = self.grant(self.save(**material("长文", line)))
        hit, = self.hits(large, query="XYZ")
        self.assertEqual((hit["start"], hit["end"], hit["text"]), (1, 1, line[-350:]))
        self.assertIsNone(self.verify(reference(hit)))
        books = [self.grant(self.save(**material(f"笔记{i}", "\n\n".join(f"分段{j}" for j in range(18)))))
                 for i in range(5)]
        results = self.hits(*books)
        self.assertEqual(len(results), 12)
        self.assertEqual({h["id"] for h in results}, {d["id"] for d in books})
        self.assertNotIn(large["id"], {h["id"] for h in results})
        self.assertTrue(all(0 < len(h["text"]) <= 350 for h in results))
        self.assertIsNone(self.verify(*(reference(h) for h in results)))
        for bad in ([], [large, large], [large, *books]):
            with self.assertRaises(ValueError):
                self.hits(*bad)
        for field in ({"query": "x" * 121}, {"query": None}, {"allow": [large]}, {"allow": [None]}):
            with self.assertRaises(ValueError):
                self.post("search", **{"query": "", "allow": [pair(large)], **field})
        self.post("revoke", **pair(large))
        with self.assertRaises(AIServiceError):
            self.hits(books[0], large)

    def test_revoke_regrant_reupload_and_secure_drop_invalidate_every_old_reference(self):
        # Include the normal learning schema in this case and preserve unrelated records.
        with closing(server_runtime.connect(self.path)) as db, db:
            db.execute("CREATE TABLE synthetic_sibling (v TEXT)")
            db.execute("INSERT INTO synthetic_sibling VALUES ('unchanged')")
        old = self.grant(self.save(**material("正文", "synthetic-old-content")))
        ref = reference(self.hits(old)[0])
        disabled = self.post("revoke", **pair(old))["documents"][0]
        self.assertFalse(disabled["enabled"])
        self.assertNotEqual(disabled["revision"], old["revision"])
        for item in (ref, {**ref, **pair(disabled)}):
            with self.assertRaises(AIServiceError):
                self.verify(item)
        current = self.grant(disabled)
        with self.assertRaises(AIServiceError):
            self.verify(ref)
        granted_ref = reference(self.hits(current)[0])
        new = self.save(**pair(current), title="重传", kind="md", pages=[{"page": 1, "text": "synthetic-new-content"}])
        self.assertEqual(new["id"], old["id"])
        self.assertEqual(new["version"], 2)
        self.assertFalse(new["enabled"])
        self.assertNotEqual(new["revision"], current["revision"])
        with self.assertRaises(AIServiceError):
            self.verify(granted_ref)
        with self.assertRaises(AIServiceError):
            self.hits(new)
        with self.assertRaises(AIServiceError):
            self.post("drop", **pair(current))
        active = self.grant(new)
        self.assertEqual([h["text"] for h in self.hits(active)], ["synthetic-new-content"])
        self.assertNotIn(b"synthetic-old-content", self.path.read_bytes())
        newest = reference(self.hits(active)[0])
        self.assertEqual(self.post("drop", **pair(active))["documents"], [])
        with self.assertRaises(AIServiceError):
            self.verify(newest)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM personal_document_pages").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT v FROM synthetic_sibling").fetchone()[0], "unchanged")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertNotIn(b"synthetic-new-content", self.path.read_bytes())
        self.assertNotEqual(self.save(title="重传")["id"], old["id"])

    def test_title_collisions_limit_and_failed_upload_rollback(self):
        original = self.grant(self.save(title="API 笔记"))
        other = self.save(title="其他资料")
        for fields in ({}, pair(other)):
            with self.assertRaises(AIServiceError) as conflict:
                self.save(title=" ＡＰＩ  笔记 ", **fields)
            self.assertEqual(conflict.exception.status, 409)
        for i in range(18):
            self.save(title=f"独立条目{i}")
        with self.assertRaises(ValueError):
            self.save(title="超过上限")
        self.assertEqual(self.save(**pair(other), title="更新")["version"], 2)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TRIGGER synthetic_failure BEFORE INSERT ON personal_document_pages
                          BEGIN SELECT RAISE(ABORT, 'never-print-me'); END""")
        with self.assertRaises(AIServiceError) as failure:
            self.save(**pair(original), title="更新失败")
        self.assertNotIn("never-print-me", failure.exception.user_message)
        self.assertIn(original, self.listing()["documents"])
        self.assertEqual(self.hits(original)[0]["text"], "第一段材料")

    def test_other_login_foreign_account_and_swapped_database(self):
        book = self.grant(self.save())
        ref = reference(self.hits(book)[0])
        user = auth.create_user("SyntheticDocsB", "synthetic-pass")
        token = auth.create_session(user["id"])
        listing = docs.manage(user, token, None)
        self.assertEqual(listing["documents"], [])
        relogin = auth.create_session(self.owner)
        for account, cookie in ((user, token), (self.user, relogin)):
            with self.assertRaises(AIServiceError) as stale:
                docs.manage(account, cookie, {"op": "drop", "scope": self.scope, **pair(book)})
            self.assertEqual(stale.exception.status, 403)
        for body in ({"op": "search", "allow": [pair(book)], "query": ""},
                     {"op": "save", **material(), **pair(book)}, {"op": "grant", **pair(book), "consent": True},
                     {"op": "revoke", **pair(book)}, {"op": "drop", **pair(book)}):
            with self.assertRaises(AIServiceError):
                docs.manage(user, token, {**body, "scope": listing["scope"]})
        with self.assertRaises(AIServiceError):
            docs.verify(user, token, [ref])
        with self.assertRaises(AIServiceError):
            docs.manage(self.user, token, None)
        self.assertIsNone(self.verify(ref))
        with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(auth.user_db_path(user["username"]))) as dest:
            source.backup(dest)
        with self.assertRaises(AIServiceError):
            docs.manage(user, token, None)
        with closing(auth.connect_auth()) as gate:
            gate.execute("BEGIN")
            with self.assertRaises(AIServiceError):
                docs.verify_current(user["id"], [ref], gate)
        auth.destroy_session(self.token)
        with self.assertRaises(AIServiceError) as revoked:
            self.verify(ref)
        self.assertEqual(revoked.exception.status, 401)
        auth.set_user_active(self.user["username"], False)
        with closing(auth.connect_auth()) as gate:
            gate.execute("BEGIN")
            with self.assertRaises(AIServiceError):
                docs.verify_current(self.owner, [ref], gate)

    def test_logout_before_the_write_gate_aborts_save(self):
        other_session = auth.create_session(self.owner)
        prepare = docs._prepare

        def logout(body):
            prepared = prepare(body)
            auth.destroy_session(self.token)
            return prepared

        with patch.object(docs, "_prepare", side_effect=logout), self.assertRaises(AIServiceError) as denied:
            self.save()
        self.assertEqual(denied.exception.status, 401)
        self.assertEqual(docs.manage(self.user, other_session, None)["documents"], [])

    def test_withdrawal_or_logout_during_search_blocks_the_response(self):
        with closing(server_runtime.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        search = docs._search
        book = self.grant(self.save())

        def withdraw_during_scan(db, body):
            result = search(db, body)
            self.post("revoke", **pair(book))
            return result

        with patch.object(docs, "_search", side_effect=withdraw_during_scan), self.assertRaises(AIServiceError) as stale:
            self.hits(book)
        self.assertEqual(stale.exception.status, 409)
        book = self.grant(self.listing()["documents"][0])

        def logout_during_scan(db, body):
            result = search(db, body)
            auth.destroy_session(self.token)
            return result

        with patch.object(docs, "_search", side_effect=logout_during_scan), self.assertRaises(AIServiceError) as logged_out:
            self.hits(book)
        self.assertEqual(logged_out.exception.status, 401)

    def test_two_concurrent_replacements_only_one_revision_commits(self):
        original = self.grant(self.save())
        barrier = Barrier(2)

        def update(number):
            barrier.wait(timeout=5)
            try:
                return self.save(**pair(original), **material("同一标题", f"并发候选{number}"))
            except AIServiceError as exc:
                return exc.status

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(update, (1, 2)))
        self.assertEqual(results.count(409), 1)
        winner = 1 - results.index(409)
        self.assertEqual(self.listing()["documents"], [results[winner]])
        self.assertEqual(results[winner]["version"], 2)
        self.assertFalse(results[winner]["enabled"])
        self.assertEqual(self.hits(self.grant(results[winner]))[0]["text"], f"并发候选{winner + 1}")
