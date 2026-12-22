"""Personal profiles use real per-user SQLite evidence and a synthetic upstream."""
import hashlib
import json
import os
import sqlite3
import stat
import unittest
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from interview_forge.ai.chat import coach_learning, coach_profile
from interview_forge.core.runtime import server_runtime
from interview_forge.services import study
from interview_forge.services.auth import connect_auth, create_session, create_user, set_user_active, user_db_path
from tests import test_coach_learning as learning


class CoachProfileTests(unittest.TestCase):
    url = "/api/chat/learning-profile"
    question = "请解读我的近7天学习画像，可用30分钟"

    def setUp(self):
        self.base = learning.CoachLearningTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.site, self.client = self.base.site, self.base.client
        self.day = server_runtime.business_now().date()
        self.today = self.day.isoformat()

    def grant(self):
        self.base.enable()
        gate = self.client.get(self.base.access).json()["profile_gate"]
        response = self.client.post(self.url + "/enable", json={"profile_gate": gate})
        self.assertEqual(response.status_code, 200, response.text)
        return gate

    def panel(self, days=7, minutes=30, status=200):
        response = self.client.post(self.url, json={"days": days, "minutes": minutes})
        self.assertEqual(response.status_code, status, response.text)
        if status == 200:
            self.assertIn("no-store", response.headers["cache-control"])
        return response.json()

    def seed(self):
        with closing(sqlite3.connect(self.site.db)) as db, db:
            db.executemany("INSERT INTO submissions(problem_id,status,submitted_at) VALUES(?,?,?)",
                [(pid, result, (self.day - timedelta(days=ago)).isoformat()+"T08:00:00+08:00")
                 for pid, result, ago in [(146,"wa",0), (146,"ac",0), (146,"wa",0), (206,"ac",3),
                                          (146,"ac",6), (1,"ac",7), (1,"wa",13), (146,"wa",14),
                                          (1,"ac",30), (1,"ac",60), (1,"wa",-1)]])
            db.execute("INSERT INTO settings(key,value) VALUES('daily_goal_rounds','4') ON CONFLICT(key) DO UPDATE SET value='4'")
            db.execute("""INSERT INTO acm_submissions(problem_key,language,code,accepted,submitted_at)
                          VALUES('hot100-1','python','never_read_this_source',1,?)""",
                       ((self.day - timedelta(days=1)).isoformat()+" 16:30:00",))
            for pid, offset in [(146,3), (206,-1), (1,4)]:
                db.execute("""INSERT INTO review_cards(target_type,target_id,stability,difficulty,due_date,
                              last_reviewed_at,scheduled_days,updated_at) VALUES('problem',?,2,3,?,?,2,?)""",
                           (str(pid), (self.day + timedelta(days=offset)).isoformat(),self.today,self.today))

    def record(self, revision, *, delete=False, **overrides):
        payload = {"revision": revision, "problem_id": 146, "date": self.today}
        if not delete:
            payload.update(completion="assisted", error="boundary")
        return self.client.request("DELETE" if delete else "PUT", self.url + "/memory", json={**payload, **overrides})

    def test_separate_opt_in_and_no_silent_restore(self):
        self.panel(status=403)
        self.base.enable()
        self.panel(status=403)
        self.assertEqual(self.site.send(message=self.question).status_code, 403)
        gate = self.grant()
        empty = self.panel()
        self.assertEqual(empty["profile"]["topic"], "none")
        self.assertEqual(empty["profile"]["goal"], 0)
        self.assertEqual(empty["profile"]["error"], "none")
        self.assertEqual(empty["profile"]["reason"], "practice")
        self.assertEqual(empty["profile"]["submits"], 0)
        current = {p["category"] for p in coach_profile.PROBLEM_BY_ID.values()}
        self.assertEqual(len(current), 17)
        self.assertEqual({t["topic"] for t in empty["topics"]}, current)
        for t in empty["topics"]:
            self.assertTrue(set(t["parents"]) <= current)
            self.assertEqual(coach_profile.PROBLEM_BY_ID[t["example"]["problem_id"]]["category"], t["topic"])
        self.assertFalse(self.site.hub.calls)
        self.base.withdraw()
        self.base.enable()
        self.assertEqual(self.client.post(self.url+"/enable", json={"profile_gate":gate}).status_code,409)
        self.panel(status=403)
        self.assertEqual(self.site.counts(), (0,0,0))

    def test_retired_handwriting_is_not_profile_evidence_but_old_label_can_be_removed(self):
        self.grant()
        with closing(sqlite3.connect(self.site.db)) as db, db:
            db.executemany("INSERT INTO submissions(problem_id,status,submitted_at) VALUES(?,?,?)",
                           [(pid, "ac", self.today+"T08:00:00+08:00") for pid in (9001, 9010, 706)])
        with closing(connect_auth()) as gate, gate:
            gate.execute("""INSERT INTO coach_profile_memory
                SELECT grant_id,9001,?,'independent','none' FROM coach_learning_grants WHERE user_id=?""",
                (self.today, self.base.owner))
        panel = self.panel()
        self.assertEqual((panel["profile"]["submits"], panel["profile"]["independent"]), (1, 0))
        self.assertEqual([e["problem_id"] for e in panel["evidence"]], [706])
        self.assertEqual([n["problem_id"] for n in panel["notes"]], [9001])
        self.assertEqual(self.record(panel["revision"], problem_id=9001).status_code, 400)
        self.assertEqual(self.record(panel["revision"], problem_id=9001, delete=True).status_code, 200)
        self.assertEqual(self.panel()["notes"], [])
        self.assertFalse(self.site.hub.calls)

    def test_periods_counts_native_source_fsrs_and_plan_are_read_only(self):
        self.grant()
        self.seed()
        with closing(sqlite3.connect(self.site.db)) as db:
            before = list(db.iterdump())
            for days, totals in [(1,(4,2,0,0)), (7,(6,4,2,1)), (30,(9,5,1,1))]:
                panel = self.panel(days=days)
                p = panel["profile"]
                self.assertEqual(tuple(p[key] for key in ("submits","ac_submits","previous_submits","previous_ac_submits")), totals)
                self.assertEqual((p["due"],p["problem_id"],p["reason"]), (1,206,"due"))
                self.assertEqual(panel["today_rounds"], 2)
                self.assertEqual(len(panel["plan"]), 2)
                self.assertEqual(panel["plan"][0]["problem_id"], 206)
                self.assertEqual((p["goal"],p["topic"],p["error"]), (4,"链表","none"))
                self.assertNotIn("never_read_this_source",str(panel))
                self.assertEqual(set(t["topic"] for t in panel["topics"]), set(coach_profile.PARENTS))
            self.assertEqual(len(self.panel(minutes=5)["plan"]), 1)
            self.assertTrue(self.panel(minutes=5)["plan"][0]["preview_only"])
            self.assertEqual(list(db.iterdump()), before)
            db.execute("UPDATE review_cards SET due_date='2099-01-01'")
            db.execute("INSERT INTO submissions(problem_id,status,submitted_at) VALUES(21,'wa',?)",
                       (self.today+"T09:00:00+08:00",))
            db.commit()
            self.assertEqual(self.panel()["profile"]["reason"], "weak")
            self.assertEqual(self.panel()["profile"]["problem_id"], 21)
        self.assertEqual(self.site.counts(), (0,0,0))
        self.assertFalse(self.site.hub.calls)

    def test_only_verified_tags_latest_completion_and_stale_change(self):
        self.grant()
        self.seed()
        revision = self.panel()["revision"]
        for invalid in [{"problem_id":True},{"problem_id":1},{"problem_id":999},{"date":"wrong"},
                        {"user_id":self.base.owner},{"error":"unsupported"},{"completion":"sure"},
                        {"completion":"none","error":"none"},{"text":"private"}]:
            self.assertEqual(self.record(revision, **invalid).status_code,400)
        self.assertEqual(self.record(revision).status_code,200)
        self.assertEqual(self.record(revision,delete=True).status_code,409)
        revision = self.panel()["revision"]
        self.assertEqual(self.record(revision, date=(self.day-timedelta(days=6)).isoformat(),
                                     completion="independent", error="none").status_code,200)
        p = self.panel()["profile"]
        self.assertEqual((p["independent"],p["assisted"],p["error"]), (0,1,"boundary"))
        self.assertEqual(self.record(self.panel()["revision"],completion="independent",error="logic").status_code,200)
        p = self.panel()["profile"]
        self.assertEqual((p["independent"],p["assisted"],p["error"]), (1,0,"logic"))
        self.assertEqual(self.record(self.panel()["revision"],delete=True).status_code,200)
        self.assertEqual(self.panel(days=1)["profile"]["independent"],0)
        self.assertEqual(self.panel()["profile"]["error"], "none")

    def test_signed_minimal_envelope_no_recharge_and_corrected_session_revoked(self):
        self.grant()
        self.seed()
        self.record(self.panel()["revision"])
        panel = self.panel()
        for _ in range(2):
            self.site.done(self.site.send(message=self.question))
        self.assertEqual(len(self.site.hub.sent),1)
        self.assertEqual(set(self.site.hub.sent[0]), {"input_text","client_token","learning_context"})
        self.assertEqual(self.base.verify(), {"profile":panel["profile"]})
        self.assertEqual(set(panel["profile"]), set("date days goal minutes submits ac_submits previous_submits previous_ac_submits independent assisted due topic topic_submits topic_ac_submits error problem_id reason".split()))
        self.assertEqual(self.site.counts(), (2,1,1))
        self.base.fail_remove = True
        response = self.record(panel["revision"],completion="independent")
        self.assertTrue(response.json()["invalidated"])
        self.assertEqual(self.client.get(self.base.access).json()["pending"],1)
        self.assertEqual(self.site.send(message=self.question).status_code,404)
        self.assertEqual(self.client.get(self.site.status).status_code,404)
        self.assertNotIn(self.question.encode(),study.export_database_snapshot(self.site.db))
        self.assertTrue(self.client.get(self.base.access).json()["profile"])
        self.assertEqual(self.panel()["profile"]["independent"],1)

    def test_withdrawal_removes_memories_and_blocks_old_binding(self):
        self.grant()
        self.seed()
        self.record(self.panel()["revision"])
        revision = self.panel()["revision"]
        self.site.done(self.site.send(message=self.question))
        self.base.withdraw()
        self.panel(status=403)
        self.grant()
        self.assertEqual(self.panel()["notes"], [])
        self.assertEqual(self.record(revision).status_code,409)
        self.assertEqual(self.site.send(message=self.question).status_code,404)
        with closing(connect_auth()) as db:
            self.assertFalse(db.execute("SELECT * FROM coach_profile_memory").fetchall())
        set_user_active(self.site.site.user["username"], False)
        with closing(connect_auth()) as db:
            self.assertFalse(db.execute("SELECT * FROM coach_profile_access").fetchall())

    def test_restored_stale_profile_revision_cannot_reopen_corrected_memory(self):
        self.grant()
        self.seed()
        self.assertEqual(self.record(self.panel()["revision"]).status_code,200)
        before = self.panel()["revision"]
        self.site.done(self.site.send(message=self.question))
        with closing(connect_auth()) as auth, closing(sqlite3.connect(":memory:")) as snapshot:
            auth.backup(snapshot)
            self.assertEqual(self.record(before,delete=True).status_code,200)
            snapshot.backup(auth)
        self.panel(status=403)
        self.assertFalse(self.client.get(self.base.access).json()["profile"])
        self.assertEqual(self.client.get(self.site.base+"/messages").status_code,404)
        self.assertEqual(self.site.send(message=self.question).status_code,404)
        self.assertNotIn(self.question.encode(),study.export_database_snapshot(self.site.db))
        self.grant()
        self.assertEqual(self.panel()["profile"]["assisted"],0)
        self.assertEqual(self.client.get(self.site.base+"/messages").status_code,404)

    def test_account_deletion_removes_grant_notes_and_export_access(self):
        self.grant()
        self.seed()
        self.record(self.panel()["revision"])
        self.site.done(self.site.send(message=self.question))
        with closing(connect_auth()) as db:
            db.execute("DELETE FROM users WHERE id=?", (self.base.owner,))
            self.assertFalse(db.execute("SELECT * FROM coach_profile_memory").fetchall())
            self.assertFalse(db.execute("SELECT * FROM coach_profile_access").fetchall())
            self.assertIsNotNone(db.execute("SELECT revoked_at FROM coach_learning_sessions").fetchone()[0])
        with self.assertRaises(PermissionError):
            study.export_database_snapshot(self.site.db)

    def test_restore_wrong_learning_db_blocks_source_history_profile_and_signature(self):
        self.grant()
        self.seed()
        self.site.done(self.site.send(message=self.question))
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            old = "/api/chat/sessions/" + self.client.post("/api/chat/sessions", json={}).json()["id"]
            from tests.test_coach_takeover import old_receipt
            old_receipt(self.site,old.split("/")[-1],"private legacy question","legacyA6")
        bob = create_user("ProfileOther", "test-pass-2")
        self.client.cookies.set("forge_session", create_session(int(bob["id"])))
        self.grant()
        self.assertEqual(self.panel()["profile"]["submits"], 0)
        own = "/api/chat/sessions/" + self.client.post("/api/chat/sessions", json={}).json()["id"]
        path = user_db_path("ProfileOther")
        with closing(sqlite3.connect(self.site.db)) as source, closing(sqlite3.connect(path)) as wrong:
            source.backup(wrong)
            marker = wrong.execute("SELECT binding FROM if_learning_owner").fetchone()[0]
        calls = len(self.site.hub.calls)
        for url in ["/api/export?kind=db","/api/export?kind=records","/api/chat/sessions",
                    old+"/messages","/api/chat/memories","/api/chat/sessions/"+self.site.sid+"/messages"]:
            response = self.client.get(url)
            self.assertIn(response.status_code, [403,404], url)
            for value in ("never_read_this_source", "private legacy question", self.question, marker):
                self.assertNotIn(value.encode(), response.content)
        self.panel(status=403)
        self.assertEqual(self.client.post(own+"/stream",json={"message":self.question,
                         "client_request_id":"wrongDb"}).status_code, 403)
        with self.assertRaises(PermissionError):
            study.export_database_snapshot(path)
        with self.assertRaises(PermissionError):
            server_runtime.connect(path)
        self.assertEqual(len(self.site.hub.calls),calls)
        with closing(sqlite3.connect(path)) as wrong:
            self.assertEqual(wrong.execute("SELECT binding FROM if_learning_owner").fetchone()[0],marker)

    def test_tag_removed_from_export_and_never_recreated_when_missing(self):
        with closing(sqlite3.connect(self.site.db)) as db:
            binding = db.execute("SELECT binding FROM if_learning_owner").fetchone()[0]
            self.assertNotIn(binding.encode(), study.export_database_snapshot(self.site.db))
            db.execute("DROP TABLE if_learning_owner")
            db.commit()
        self.assertEqual(self.client.get("/api/chat/sessions").status_code,403)
        self.assertEqual(self.client.get("/api/export?kind=db").status_code,403)

    def test_legacy_migration_requires_two_verified_snapshots_and_is_lazy(self):
        from tools.coach_owner_audit import stage_verified
        from interview_forge.services.learning_owner import checked_path, OwnershipConflict
        bob = create_user("LegacyAccount", "test-pass-2")
        path = user_db_path("LegacyAccount")
        path.parent.mkdir()
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE local_records (id INTEGER PRIMARY KEY)")
        with closing(sqlite3.connect(self.site.db)) as db:
            db.execute("DROP TABLE if_learning_owner")
        with closing(connect_auth()) as gate:
            gate.execute("DELETE FROM learning_db_owners")
        with self.assertRaises(OwnershipConflict):
            checked_path(bob["id"], "LegacyAccount")

        def snapshot(label):
            root = Path(server_runtime.AUTH_DB_PATH).parent
            folder = root/label
            entries = [{"category":"migration copy","source":str(path),"backup":"omitted"}]
            for source in (Path(server_runtime.AUTH_DB_PATH), self.site.db, path):
                dest = folder/source.relative_to(root)
                dest.parent.mkdir(parents=True,exist_ok=True)
                with closing(sqlite3.connect(source)) as live, closing(sqlite3.connect(dest)) as backup:
                    live.backup(backup)
                entries.append(dict(category="auth" if source.name=="auth.db" else "user DB",
                    source=str(source), backup=str(dest.relative_to(folder)),
                    sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
            (folder/"db-manifest.json").write_text(json.dumps(entries),encoding="utf8")
            return folder

        old, fresh = snapshot("old"), snapshot("fresh")
        unchanged = path.read_bytes()
        with closing(connect_auth()) as gate:
            gate.execute("DROP TABLE learning_db_owners")
            gate.execute("DROP TABLE learning_db_admissions")
        self.assertEqual(stage_verified(fresh,old)["same_prior_snapshot"],1)
        with closing(sqlite3.connect(server_runtime.AUTH_DB_PATH)) as gate:
            self.assertFalse(gate.execute("SELECT 1 FROM sqlite_master WHERE name='learning_db_admissions'").fetchone())
        for _ in range(2):
            counts = stage_verified(fresh,old,record=True)
            self.assertEqual((counts["coach_bound"],counts["same_prior_snapshot"]),(1,1))
        self.assertEqual(unchanged,path.read_bytes())
        self.assertEqual(self.client.get("/api/chat/sessions").status_code,200)
        self.assertEqual(unchanged,path.read_bytes())
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("INSERT INTO local_records DEFAULT VALUES")
        with self.assertRaises(OwnershipConflict):
            checked_path(bob["id"],"LegacyAccount")
        with closing(sqlite3.connect(fresh/path.relative_to(Path(server_runtime.AUTH_DB_PATH).parent))) as saved, \
             closing(sqlite3.connect(path)) as db:
            saved.backup(db)
        self.assertEqual(checked_path(bob["id"],"LegacyAccount"),path)
        with closing(connect_auth()) as gate:
            self.assertEqual(gate.execute("SELECT count(*) FROM learning_db_admissions").fetchone()[0],0)
            self.assertEqual(gate.execute("SELECT count(*) FROM learning_db_owners").fetchone()[0],2)

    def test_deleted_names_or_existing_directories_cannot_be_adopted(self):
        retired = create_user("NoDirectory", "synthetic-only")
        with closing(connect_auth()) as db:
            db.execute("DELETE FROM users WHERE id=?", (retired["id"],))
        for name in ("NoDirectory","nodirectory"):
            with self.assertRaisesRegex(ValueError, "用户名已被占用"):
                create_user(name, "synthetic-only")
        self.assertGreater(create_user("NewAccount", "synthetic-only")["id"], retired["id"])
        old = user_db_path("PriorUser")
        old.parent.mkdir()
        with self.assertRaisesRegex(ValueError, "用户名已被占用"):
            create_user("PriorUser", "synthetic-only")
        old.write_bytes(b"keep untouched")
        with self.assertRaisesRegex(ValueError, "用户名已被占用"):
            create_user("PRIORUSER", "synthetic-only")
        self.assertEqual(old.read_bytes(), b"keep untouched")

    def test_linked_account_directories_are_never_adopted(self):
        linked = user_db_path("AccountLink").parent
        try:
            linked.symlink_to(self.site.db.parent, target_is_directory=True)
        except OSError:
            # Windows without developer-mode link privileges: exercise the
            # exact lstat/reparse branch without requesting elevated rights.
            linked.mkdir()
            original = Path.lstat
            for mode, flags in [(stat.S_IFLNK,0), (stat.S_IFDIR,0x400)]:
                info = SimpleNamespace(st_mode=mode,st_file_attributes=flags)
                with patch.object(Path, "lstat",lambda p: info if p == linked else original(p)):
                    with self.assertRaises(PermissionError):
                        user_db_path("AccountLink")
                    with self.assertRaisesRegex(ValueError, "用户名已被占用"):
                        create_user("AccountLink", "synthetic-only")
            return
        with self.assertRaisesRegex(ValueError, "用户名已被占用"):
            create_user("AccountLink", "synthetic-only")
        with self.assertRaises(PermissionError):
            user_db_path("AccountLink")
        dangling = user_db_path("MissingLink").parent
        dangling.symlink_to(self.site.db.parent / "absent", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "用户名已被占用"):
            create_user("MissingLink", "synthetic-only")

    def test_foreign_account_and_forged_inputs(self):
        self.grant()
        self.seed()
        self.record(self.panel()["revision"])
        rev = self.panel()["revision"]
        bob = create_user("ProfileOther", "test-pass-2")
        self.client.cookies.set("forge_session", create_session(int(bob["id"])))
        self.panel(status=403)
        self.grant()
        self.assertEqual(self.panel()["notes"],[])
        self.assertEqual(self.panel()["profile"]["submits"],0)
        self.assertEqual(self.record(rev,delete=True).status_code,409)
        self.assertEqual(self.site.send(message=self.question).status_code,404)
        self.assertEqual(self.client.post(self.url,json={"days":7,"minutes":30,"subject":"foreign"}).status_code,400)
        for days, minutes in ((True,10),(8,2),(30,True),(7,-1),(1,1441),(1,2.0)):
            self.panel(days, minutes, 400)
        self.client.cookies.clear()
        self.panel(status=401)

    def test_explicit_trigger_only_and_no_wrong_context(self):
        self.grant()
        for extra in ({"page_context":{"path":"/a","title":"B"}},{"study_mode":"hint"},{"practice_snapshot":None}):
            self.assertEqual(self.site.send(message=self.question, **extra).status_code,400)
        self.assertEqual(self.site.send(message=self.question+"\n").status_code,400)
        self.assertEqual(self.site.send(message=self.question.replace("30","1441")).status_code,400)
        self.assertEqual(self.site.counts(), (0,0,0))
        for i, message in enumerate(["不要"+self.question, "“"+self.question+"”", "示例\n"+self.question]):
            self.site.done(self.site.send(message=message,client_request_id=f"read{i}"))
            self.assertNotIn("learning_context",self.site.hub.sent[-1])

    def test_restore_without_marker_or_authorization_fails_closed(self):
        self.grant()
        self.site.done(self.site.send(message=self.question))
        with closing(sqlite3.connect(self.site.db)) as learning_db:
            self.assertEqual(learning_db.execute("SELECT count(*) FROM chat_learning_disclosures").fetchone()[0],1)
        with closing(connect_auth()) as gate:
            gate.execute("DELETE FROM coach_learning_sessions")
            gate.execute("DELETE FROM coach_learning_receipts")
        self.assertEqual(self.client.get(self.site.base+"/messages").status_code,404)
        self.assertEqual(self.client.get(self.site.status).status_code,404)
        self.assertEqual(self.client.get("/api/chat/sessions").json()["items"],[])
        self.assertNotIn(self.question.encode(),study.export_database_snapshot(self.site.db))
        self.assertEqual(self.site.send(message=self.question).status_code,404)
        self.assertEqual(len(self.site.hub.sent),1)

    def test_changed_after_reservation_before_signature_returns_conflict(self):
        self.grant()
        self.seed()
        revision = self.panel()["revision"]
        reserve = coach_learning.reserve

        def changed(*args):
            reserve(*args)
            coach_profile.remember(self.base.owner,self.site.db,dict(revision=revision,
                problem_id=146,date=self.today,completion="assisted",error="none"),delete=False)

        with patch.object(coach_learning,"reserve",side_effect=changed):
            result = self.site.send(message=self.question)
        self.assertEqual(result.status_code,409,result.text)
        self.assertFalse(self.site.hub.sent)
        self.assertEqual(self.site.counts()[:2],(0,0))

    def test_revision_changed_after_signing_prevents_dispatch_and_refunds_once(self):
        self.grant()
        self.seed()
        revision = self.panel()["revision"]
        signed = coach_learning.signed

        def changed(*args):
            envelope = signed(*args)
            coach_profile.remember(self.base.owner,self.site.db,dict(revision=revision,
                problem_id=146,date=self.today,completion="assisted",error="none"),delete=False)
            return envelope

        with patch.object(coach_learning,"signed",side_effect=changed):
            self.assertIn("coach_recover",self.site.send(message=self.question).text)
        self.assertFalse(self.site.hub.sent)
        for _ in range(2):
            self.assertEqual(self.client.get(self.site.status).json()["status"],"retryable")
            self.assertEqual(self.site.counts(),(0,0,1))

    def test_headers_lost_resolve_without_fresh_facts(self):
        self.grant()
        self.site.hub.mode = "headers"
        self.site.send(message=self.question)
        self.seed()
        self.site.hub.resolution = 200
        self.site.hub.complete(next(iter(self.site.hub.runs)))
        with patch.object(coach_learning,"project",side_effect=AssertionError("unexpected re-read")):
            self.site.done(self.site.send(message=self.question))
        self.assertEqual(len(self.site.hub.sent),1)
        self.assertEqual(self.site.counts(), (2,1,1))
