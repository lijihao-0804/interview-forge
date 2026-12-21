"""Legacy handwriting receipts remain queryable but no longer count as Hot100."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from interview_forge.core.runtime import server_runtime
from interview_forge.db.connection import connect
from interview_forge.services import study, submissions


class HandwritingProgressTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "study.db"
        chapters = [
            {"id": f"ai-handwriting:{i}", "title": str(i), "url": f"ai-handwriting/chapter-{i}.html"}
            for i in range(9001, 9011)
        ]
        manifest = {"modules": [{"id": "ai-handwriting", "title": "AI", "url": "ai-handwriting/",
                                 "chapters": chapters}]}
        now = datetime.fromisoformat("2026-03-10T12:00:00+08:00")
        bindings = patch.dict(server_runtime._values, {
            "load_library_manifest": lambda: manifest,
            "valid_content": lambda m, c: m == "ai-handwriting" and c in {ch["id"] for ch in chapters},
            "business_now": lambda: now,
            "now_parts": lambda: (now.isoformat(), "2026-03-10"),
            "_invalidate_learning_caches": lambda path: None,
        })
        bindings.start()
        self.addCleanup(bindings.stop)

    def test_history_and_dashboard(self):
        with closing(connect(self.db)) as db:
            db.executescript("""
                INSERT INTO study_events(problem_id,action,studied_at,study_date,round_no) VALUES
                    (9001,'view','2026-03-10T09:00:00+08:00','2026-03-10',NULL),
                    (9001,'complete','2026-03-01T09:00:00+08:00','2026-03-01',1),
                    (9002,'complete','2026-03-01T09:00:00+08:00','2026-03-01',1);
                INSERT INTO submissions(problem_id,status,submitted_at,lang) VALUES
                    (9001,'ac','2026-02-28T16:30:00Z','python'),
                    (9001,'ac','2026-03-01T09:30:00+08:00','java'),
                    (9001,'ac','2026-03-02T09:00:00+08:00','java'),
                    (9003,'wa','2026-03-10T09:00:00+08:00','python'),
                    (1,'ac','2026-03-10T10:00:00+08:00','python');
                INSERT INTO acm_submissions(problem_key,language,code,accepted,submitted_at)
                    VALUES ('hot100-9010','python','test',1,'2026-03-01 01:00:00');
                INSERT INTO marks VALUES ('problem','9001','weak','2026-03-01');
                INSERT INTO library_reading_position VALUES (1,'hot100:9001');
            """)
        library = study.library_data(self.db)
        self.assertEqual(library["modules"]["ai-handwriting"]["completed"], 3)
        self.assertEqual(library["resume"]["chapter_url"], "ai-handwriting/chapter-9001.html")
        self.assertNotIn("hot100:9001", library["contents"])
        self.assertEqual(library["contents"]["ai-handwriting:9001"]["rounds"], 2)
        self.assertEqual(library["contents"]["ai-handwriting:9001"]["last_activity_at"],
                         "2026-03-10T09:00:00+08:00")
        self.assertEqual(len(submissions.submissions_for_problem(9001, db_path=self.db)), 3)
        dash = study.dashboard_data(self.db)
        self.assertEqual(set(dash["problems"]), {"1"})
        self.assertEqual(dash["summary"]["completed_problems"], 1)
        self.assertEqual(dash["summary"]["today_viewed"], 0)
        self.assertEqual(dash["submissions"]["summary"]["total_submits"], 1)
        self.assertEqual(dash["marks"], {})
        self.assertEqual(set(study.problem_review_state(self.db)), {1})
        self.assertEqual({r["problem_id"] for r in dash["recent"] + dash["recent_submissions"]}, {1})
        self.assertEqual(study.daily_data(self.db, "hot100")["contents"], [])
        self.assertEqual(len(study.daily_data(self.db, "ai-handwriting")["contents"]), 3)

    def test_preexisting_database_same_day_and_resume_without_cursor(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                CREATE TABLE study_events (
                    id INTEGER PRIMARY KEY, problem_id INTEGER, event_type TEXT,
                    studied_at TEXT, study_date TEXT, round_no INTEGER
                );
                INSERT INTO study_events VALUES
                    (1,9001,'view','2026-03-09T16:00:00Z','2026-03-09',NULL),
                    (2,9001,'complete','2026-03-09T16:30:00Z','2026-03-09',1);
            """)
        library = study.library_data(self.db)
        self.assertEqual(library["resume"]["chapter_url"], "ai-handwriting/chapter-9001.html")
        result = study.complete_content("ai-handwriting", "ai-handwriting:9001",
                                        self.db, desired_retention=0.8)
        self.assertEqual((result["round_no"], result["reps"]), (1, 1))
        self.assertTrue(result["already_reviewed_today"])
        self.assertEqual(study.ac_problem_progress(self.db), {})
        with closing(connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM review_logs").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM study_events").fetchone()[0], 2)

    def test_overlapping_chapter_and_problem_dates(self):
        with closing(connect(self.db)) as db:
            db.executescript("""
                INSERT INTO submissions(problem_id,status,submitted_at) VALUES
                    (9010,'ac','2026-03-01T16:30:00Z'),
                    (1,'ac','2026-03-01T16:30:00Z'),
                    (1,'ac','2026-03-02T10:00:00+08:00');
                INSERT INTO content_events(module_id,content_id,action,studied_at,study_date,round_no)
                    VALUES ('ai-handwriting','ai-handwriting:9010','complete',
                            '2026-03-02T08:00:00+08:00','2026-03-02',1);
            """)
        cid = "ai-handwriting:9010"
        self.assertEqual(study.library_data(self.db)["contents"][cid]["rounds"], 1)
        self.assertEqual(study.ac_problem_progress(self.db)[1]["rounds"], 1)
        self.assertEqual(submissions.submission_summary(self.db)["summary"]["total_ac"], 2)
        result = study.complete_content("ai-handwriting", cid, self.db, desired_retention=0.8)
        self.assertEqual(result["round_no"], 2)

    def test_continue_card_and_rounds(self):
        with closing(connect(self.db)) as db:
            db.executescript("""
                INSERT INTO submissions(problem_id,status,submitted_at)
                    VALUES (9001,'ac','2026-03-05T09:00:00+08:00');
                INSERT INTO review_cards VALUES ('problem','9001',3,5,'2026-03-08',
                    '2026-03-05T09:00:00+08:00',3,1,0,'fsrs-4.5','2026-03-05');
            """)
        cid = "ai-handwriting:9001"
        self.assertEqual(study.library_data(self.db)["contents"][cid]["next_due"], "2026-03-08")
        for _ in range(2):
            result = study.complete_content("ai-handwriting", cid, self.db, desired_retention=0.8)
            self.assertEqual((result["round_no"], result["reps"]), (2, 2))
        progress = study.library_data(self.db)["contents"][cid]
        self.assertEqual(progress["rounds"], 2)
        self.assertEqual(progress["next_due"], result["next_due"])
        with closing(connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM content_events").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM learning_review_cards").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM review_logs").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM submissions").fetchone()[0], 1)
