"""年度报告数据组装：字段完整性、统计正确性、人格标签规则。"""
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from interview_forge.db.schema import SCHEMA
from interview_forge.services import study
from interview_forge.services.annual_report import build_annual_report


def _make_db(tmp: Path, name: str = "hot100-study.db") -> Path:
    db = tmp / name
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    return db


class AnnualReportTests(TestCase):
    def test_empty_database_returns_zeroed_report(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            report = build_annual_report("2026", db_paths=[db])
            self.assertEqual(report["year"], "2026")
            self.assertEqual(report["active_days"], 0)
            self.assertEqual(report["total_problems"], 0)
            self.assertEqual(report["persona"], [])
            self.assertEqual(report["daily_calendar"], {})
            self.assertEqual(report["daily_seconds"], {})
            self.assertEqual(report["daily_submissions"], {})
            self.assertEqual(report["daily_reviews"], {})
            for key in ("module_count", "module_events", "search_count", "keyword_count"):
                self.assertEqual(report[key], 0)
            # 结构字段必须存在，前端不必兜底
            for key in ("firsts", "latest_activity", "gym", "module_distribution",
                        "hour_histogram", "top_keywords", "longest_streak",
                        "submission_stats", "memory_stats"):
                self.assertIn(key, report)

    def test_full_counts_and_persona_beyond_top_twenty(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            paths = [_make_db(Path(raw), name) for name in ("a.db", "b.db")]
            for index, db in enumerate(paths):
                with closing(sqlite3.connect(db)) as conn, conn:
                    conn.executemany(
                        "INSERT INTO study_events(problem_id,action,studied_at,study_date) "
                        "VALUES (1,'view',?,'2026-03-01')", [("2026-03-01T12:00:00",)] * 7)
                    names = [f"m{index}-{i}" for i in range(11)]
                    conn.executemany(
                        "INSERT INTO content_events(module_id,content_id,action,studied_at,study_date,round_no) "
                        "VALUES (?,?,'complete','2026-03-01T12:00:00','2026-03-01',1)",
                        [(name, name) for name in names])
                    conn.executemany(
                        "INSERT INTO search_events(keyword,searched_at,search_date) VALUES (?,?,?)",
                        [(name, "2026-03-01", "2026-03-01") for name in names + ["shared"] * 2]
                        + [("outside", "2027-01-01", "2027-01-01")])
            report = build_annual_report("2026", paths)
            self.assertEqual((report["module_count"], report["module_events"]), (23, 36))
            self.assertEqual((report["keyword_count"], report["search_count"]), (23, 26))
            self.assertEqual(len(report["module_distribution"]), 20)
            self.assertEqual(len(report["top_keywords"]), 20)
            self.assertEqual(report["top_keywords"][0], {"keyword": "shared", "count": 4})
            # 14/33 超过 40%，实际 14/36 未达阈值。
            self.assertEqual(report["module_distribution"]["hot100"], 14)
            self.assertEqual([tag["key"] for tag in report["persona"]], ["explorer"])

    def test_daily_trends_merge_databases_without_filling_gaps(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            paths = [_make_db(Path(raw), name) for name in ("a.db", "b.db")]
            for db in paths:
                with closing(sqlite3.connect(db)) as conn, conn:
                    conn.executescript("""
                        INSERT INTO submissions(problem_id,status,submitted_at) VALUES
                            (1,'wa','2026-01-04T10:00:00'),
                            (1,'ac','2025-12-31T16:00:00Z'),
                            (1,'wa','2026-01-01T01:00:00+08:00');
                        INSERT INTO review_logs(target_type,target_id,rating,rating_name,reviewed_at,
                            elapsed_days,next_stability,next_difficulty,scheduled_days,due_date,source)
                            VALUES ('problem','1',3,'good','2025-12-31T16:00:00Z',0,1,2,1,'2026-01-02','manual');
                    """)
            report = build_annual_report("2026", paths)
            days = report["daily_submissions"]
            self.assertEqual(days, {"2026-01-01": {"total": 4, "ac": 2},
                                    "2026-01-04": {"total": 2, "ac": 0}})
            self.assertEqual(report["daily_reviews"], {"2026-01-01": 2})
            self.assertEqual(report["daily_calendar"], {"2026-01-01": 4, "2026-01-04": 2})
            for key in ("total", "ac"):
                self.assertEqual(sum(day[key] for day in days.values()), report["submission_stats"][key])
            self.assertEqual(report["total_submissions"], report["submission_stats"]["total"])
            self.assertEqual(sum(report["daily_reviews"].values()), report["total_reviews"])

    def test_counts_and_persona_from_real_events(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            # 造一条深夜浏览 + 一次提交 + 一次收藏
            catalog = study.server_runtime.PROBLEM_BY_ID
            with patch.object(study, "server_runtime", wraps=study.server_runtime) as runtime:
                runtime.PROBLEM_BY_ID = catalog
                runtime.now_parts.return_value = ("2026-04-02T23:00:00+08:00", "2026-04-02")
                self.assertTrue(study.record_view(1, db))
            conn = sqlite3.connect(db)
            conn.row_factory = sqlite3.Row
            conn.execute(
                "INSERT INTO submissions(problem_id, status, lang, submitted_at, source) "
                "VALUES (1, 'ac', 'Java', '2026-05-01T10:00:00+08:00', 'manual')")
            conn.execute(
                "INSERT INTO favorites(target_type, target_id, module_id, title, url, created_at) "
                "VALUES ('content', 'java-core:01', 'java-core', '标题', '/x', '2026-05-02T09:00:00+08:00')")
            conn.commit()
            conn.close()

            report = build_annual_report("2026", db_paths=[db])
            # 活跃日 = 站内浏览日 + 力扣 AC 日（2026-05-01）→ 2 天
            self.assertEqual(report["active_days"], 2)
            self.assertEqual(report["total_submissions"], 1)
            self.assertEqual(report["favorites"], 1)
            self.assertEqual(report["longest_streak"], 1)
            self.assertTrue(report["firsts"]["first_ac"])
            self.assertTrue(report["firsts"]["first_favorite"])

    def test_longest_streak_across_consecutive_days(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            conn = sqlite3.connect(db)
            for day in ("2026-03-01", "2026-03-02", "2026-03-03", "2026-03-06"):
                conn.execute(
                    "INSERT INTO study_events(problem_id, action, studied_at, study_date) "
                    "VALUES (1, 'view', ?, ?)", (f"{day}T10:00:00+08:00", day))
            conn.commit()
            conn.close()

            report = build_annual_report("2026", db_paths=[db])
            self.assertEqual(report["active_days"], 4)
            self.assertEqual(report["longest_streak"], 3, "3 月 1~3 日连续三天")

    def test_night_owl_persona(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            conn = sqlite3.connect(db)
            for hour in (23, 23, 0, 1, 23):
                conn.execute(
                    "INSERT INTO study_events(problem_id, action, studied_at, study_date) "
                    "VALUES (1, 'view', ?, '2026-04-01')",
                    (f"2026-04-01T{hour:02d}:00:00+08:00",))
            conn.commit()
            conn.close()

            report = build_annual_report("2026", db_paths=[db])
            labels = [t["label"] for t in report["persona"]]
            self.assertIn("夜猫子", labels)


    def test_language_names_are_case_merged(self) -> None:
        """Java 与 java 应合并成同一个语言。"""
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            conn = sqlite3.connect(db)
            for lang in ("Java", "java", "Java"):
                conn.execute(
                    "INSERT INTO submissions(problem_id, status, lang, submitted_at, source) "
                    "VALUES (1, 'ac', ?, '2026-06-01T10:00:00+08:00', 'manual')", (lang,))
            conn.commit()
            conn.close()

            report = build_annual_report("2026", db_paths=[db])
            langs = report["submission_stats"]["languages"]
            self.assertEqual(len(langs), 1)
            self.assertEqual(langs[0]["name"], "Java")
            self.assertEqual(langs[0]["count"], 3)

    def test_personal_report_scopes_shared_gym_to_signed_in_user(self) -> None:
        from fastapi.testclient import TestClient
        from interview_forge.api.app import app
        from interview_forge.services import annual_report

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            study_db = _make_db(root)
            with closing(sqlite3.connect(root / "gym.db")) as conn:
                conn.execute("CREATE TABLE gym_jobs(created_by, status, venue, result, created_at)")
                conn.executemany("INSERT INTO gym_jobs VALUES (?, ?, ?, ?, ?)", [
                    ("case_a", "succeeded", "129", '{"actual_slot":"08:00-09:00"}', "2026-05-02"),
                    ("case_a", "failed", "129", "{}", "2026-05-03"),
                    ("case_b", "succeeded", "162", '{"actual_slot":"18:00-19:00"}', "2026-05-01"),
                ])
                conn.commit()

            with patch.object(annual_report, "DB_PATH", study_db), \
                 patch("interview_forge.api.routers.study.user_db", return_value=study_db), \
                 closing(TestClient(app)) as client:
                for user, venue, rate, first in (
                    ("case_a", "129", 50, "2026-05-02"), ("case_b", "162", 100, "2026-05-01")
                ):
                    with self.subTest(user=user), patch(
                        "interview_forge.api.support.current_user", return_value={"username": user, "role": "user"}
                    ):
                        response = client.get("/api/report/annual?year=2026")
                        self.assertEqual(response.status_code, 200)
                        self.assertIn("no-store", response.headers["cache-control"])
                        report = response.json()
                        self.assertEqual(report["gym"]["total"], 1)
                        self.assertEqual(report["gym"]["venue"], venue)
                        self.assertEqual(report["gym"]["success_rate"], rate)
                        self.assertEqual(report["firsts"]["first_gym"], first)
                self.assertEqual(build_annual_report("2026", [study_db])["gym"]["total"], 0)
                self.assertEqual(build_annual_report("2026")["gym"]["total"], 2)

    def test_year_boundary_uses_shanghai_day_for_all_submission_stats(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            conn = sqlite3.connect(db)
            conn.executemany(
                "INSERT INTO submissions(problem_id, status, lang, submitted_at) VALUES (1, ?, ?, ?)",
                [("ac", "Java", "2025-12-31T17:01:00Z"), ("wa", "Java", "2026-01-01T02:00:00+08:00"),
                 ("ac", "Python", "2026-12-31T17:01:00Z")],
            )
            conn.commit()
            conn.close()
            report = build_annual_report("2026", [db])
            stats = report["submission_stats"]
            self.assertEqual((report["total_submissions"], stats["ac"], stats["ac_rate"]), (2, 1, 50))
            self.assertEqual(stats["languages"], [{"name": "Java", "count": 2}])
            self.assertEqual(report["daily_calendar"], {"2026-01-01": 1})
            self.assertEqual(report["firsts"]["first_ac"], "2026-01-01T01:01:00+08:00")

    def test_duration_sums_targets_and_databases_without_inventing_time(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            paths = [_make_db(Path(raw), name) for name in ("a.db", "b.db")]
            for db in paths:
                with closing(sqlite3.connect(db)) as conn, conn:
                    conn.executemany(
                        "INSERT INTO study_duration(study_date,target_type,target_id,seconds,updated_at) "
                        "VALUES (?, 'problem', ?, ?, '2027-01-01')",
                        [("2026-01-01", "1", 25), ("2026-01-01", "2", 35),
                         ("2026-01-02", "1", 0), ("2027-01-01", "1", 45)])
            with closing(sqlite3.connect(paths[0])) as conn, conn:
                conn.execute("INSERT INTO submissions(problem_id,status,submitted_at) "
                             "VALUES (1,'wa','2026-01-03T23:00:00+08:00')")
            report = build_annual_report("2026", paths)
            self.assertEqual(report["daily_seconds"], {"2026-01-01": 120})
            self.assertEqual(report["total_seconds"], 120)
            self.assertEqual(report["daily_calendar"], {"2026-01-01": 2, "2026-01-03": 1})
            self.assertIsNone(report["firsts"]["first_ac"])

    def test_views_modules_and_local_clocks(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.executescript("""
                    INSERT INTO study_events(problem_id,action,studied_at,study_date,round_no) VALUES
                        (1,'complete','2026-01-01T00:01:00+08:00','2026-01-01',1),
                        (1,'view','2026-01-01T02:00:00+08:00','2026-01-01',NULL),
                        (9001,'view','2026-01-01T03:00:00+08:00','2026-01-01',NULL);
                    INSERT INTO content_events(module_id,content_id,action,studied_at,study_date)
                        VALUES ('java-core','java-core:01','view','2025-12-31T17:00:00Z','2026-01-01');
                    INSERT INTO daily_latest_activity(activity_date,latest_at,target_type,target_id) VALUES
                        ('2026-01-01','2026-01-01T15:20:00Z','problem','1'),
                        ('2026-01-02','2026-01-02T22:00:00+08:00','problem','2');
                    INSERT INTO favorites(target_type,target_id,created_at) VALUES
                        ('problem','1','2025-12-31T16:01:00Z'), ('problem','2','2026-12-31T16:00:00Z');
                """)
            report = build_annual_report("2026", [db])
            self.assertEqual(report["total_problems"], 1)
            self.assertEqual(report["total_contents"], 2)
            self.assertEqual(report["module_distribution"], {"hot100": 2, "java-core": 1, "ai-handwriting": 1})
            self.assertEqual(report["hour_histogram"], {0: 1, 1: 1, 2: 1, 3: 1})
            self.assertEqual(report["firsts"]["first_view"], "2026-01-01T01:00:00+08:00")
            self.assertEqual(report["latest_activity"]["clock"], "23:20:00")
            self.assertEqual(report["favorites"], 1)
            self.assertEqual(report["firsts"]["first_favorite"], "2026-01-01T00:01:00+08:00")
            self.assertEqual(report["daily_calendar"], {"2026-01-01": 2})

    def test_memory_uses_last_rating_per_target_in_report_year(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.executemany(
                    "INSERT INTO review_logs(target_type,target_id,rating,rating_name,reviewed_at,elapsed_days,"
                    "next_stability,next_difficulty,scheduled_days,due_date,source) "
                    "VALUES (?, '1', 3, 'good', ?, 0, ?, ?, 1, '2027-01-01', ?)",
                    [("problem", "2025-12-31T16:00:00Z", 1, 2, "leetcode_ac"),
                     ("problem", "2026-01-02T12:00:00+08:00", 7, 5, "manual"),
                     ("problem", "2026-01-02T12:00:00+08:00", 8, 4, "manual"),
                     ("content", "2026-01-02T23:00:00", 4, 6, "manual"),
                     ("problem", "2026-12-31T16:00:00Z", 99, 9, "manual")])
            report = build_annual_report("2026", [db])
            self.assertEqual(report["total_reviews"], 4)
            self.assertEqual(report["daily_reviews"], {"2026-01-01": 1, "2026-01-02": 3})
            self.assertEqual(report["firsts"]["first_review"], "2026-01-01T00:00:00+08:00")
            self.assertEqual(report["memory_stats"], {
                "cards": 2, "avg_stability": 6, "max_stability": 8, "avg_difficulty": 5})
            self.assertEqual(report["longest_streak"], 2)
            self.assertEqual(report["daily_calendar"], {"2026-01-01": 1, "2026-01-02": 1})

    def test_native_and_supplement_attempts_count_once(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.executescript("""
                    INSERT INTO acm_submissions(problem_key,language,code,accepted,submitted_at) VALUES
                        ('hot100-1','java','',1,'2025-12-31 16:00:00'),
                        ('hot200-2','Java','',0,'2025-12-31 17:00:00');
                    INSERT INTO supplement_submissions VALUES
                        (1,'hot200-extra:0002','ac','Java','2026-01-01T03:00:00+08:00',12,NULL);
                """)
            report = build_annual_report("2026", [db])
            self.assertEqual(report["firsts"]["first_ac"], "2026-01-01T00:00:00+08:00")
            self.assertEqual(report["daily_submissions"], {"2026-01-01": {"total": 3, "ac": 2}})
            self.assertEqual(report["daily_calendar"], {"2026-01-01": 1})
            self.assertEqual(report["submission_stats"], {
                "total": 3, "ac": 2, "ac_rate": 67, "fastest_ms": 12,
                "languages": [{"name": "Java", "count": 3}]})

    def test_read_only_missing_and_legacy_databases(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            missing = Path(raw) / "missing.db"
            legacy = Path(raw) / "legacy.db"
            with closing(sqlite3.connect(legacy)) as conn, conn:
                conn.execute("CREATE TABLE study_events(problem_id,action,studied_at,study_date)")
                conn.execute("INSERT INTO study_events VALUES (1,'view','2026-01-01T23:30:00','2026-01-01')")
            before = legacy.read_bytes()
            with patch("interview_forge.services.annual_report.server_runtime") as runtime:
                runtime.business_now.return_value.year = 2026
                report = build_annual_report(db_paths=[missing, legacy])
            self.assertFalse(missing.exists())
            self.assertEqual(legacy.read_bytes(), before)
            self.assertEqual(report["hour_histogram"], {23: 1})

    def test_read_only_connection_still_checks_ownership(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            db = _make_db(Path(raw))
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.execute("INSERT INTO submissions(problem_id,status,submitted_at) "
                             "VALUES (1,'ac','2026-01-01T01:00:00+08:00')")
            with patch("interview_forge.services.learning_owner.validate_connection",
                       side_effect=PermissionError) as validate:
                report = build_annual_report("2026", [db])
            validate.assert_called_once()
            self.assertEqual(report["total_submissions"], 0)
