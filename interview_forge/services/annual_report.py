"""年度报告数据组装：把分散在各表里的信息汇总成一份可直接渲染的报告数据。

设计原则：
- 只读，不写库；所有统计都基于现有表实时聚合
- 个人报告读取指定学习库和该账号的体育馆预约；内部全站汇总可遍历全部学习库
- 缺失数据返回 0 / 空数组，前端不必做大量兜底
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date as date_cls
from datetime import timedelta
from pathlib import Path

from interview_forge.core.runtime import server_runtime

DB_PATH = server_runtime.DB_PATH


def _db_paths(db_paths: list[Path] | None) -> list[Path]:
    if db_paths is not None:
        return [Path(p) for p in db_paths]
    users_dir = DB_PATH.parent / "users"
    paths = sorted(users_dir.glob("*/hot100-study.db")) if users_dir.is_dir() else []
    if DB_PATH.exists():
        paths = [DB_PATH, *paths]
    return paths


def _connect(path: Path) -> sqlite3.Connection | None:
    from interview_forge.services.learning_owner import validate_connection

    # 通用 connect 会建库、迁移和回填。报告只读已有文件，保留学习库归属校验。
    conn = None
    try:
        conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        validate_connection(path, conn, discovery=True)
        return conn
    except (OSError, sqlite3.Error):
        if conn is not None:
            conn.close()
        return None


def _local_time(column: str) -> str:
    # 历史无偏移时间按业务本地时间解释。原生判题的 UTC 时间由提交视图转换。
    return (f"strftime('%Y-%m-%dT%H:%M:%S+08:00', {column}, "
            f"CASE WHEN upper(substr({column}, -1)) = 'Z' "
            f"OR substr({column}, -6, 1) IN ('+', '-') THEN '+8 hours' ELSE '+0 hours' END)")


def _persona(stats: dict) -> list[dict]:
    """根据行为数据推导人格标签（规则简单可解释，避免黑箱）。"""
    tags: list[dict] = []

    hours = stats["hour_histogram"]
    if hours:
        night = sum(n for h, n in hours.items() if h >= 22 or h < 3)
        morning = sum(n for h, n in hours.items() if 5 <= h < 9)
        total = sum(hours.values()) or 1
        if night / total >= 0.35:
            tags.append({"key": "night_owl", "label": "夜猫子", "detail": "深夜是你的主场"})
        elif morning / total >= 0.35:
            tags.append({"key": "early_bird", "label": "早鸟", "detail": "天亮就开始学"})

    modules = stats["module_distribution"]
    if modules:
        # 展示榜只保留前 20 项，画像占比按全部模块事件计算。
        top_share = max(modules.values()) / stats["module_events"]
        if top_share >= 0.4:
            tags.append({"key": "focused", "label": "专注型", "detail": "把力气用在一个方向上"})
        elif stats["module_count"] >= 12:
            tags.append({"key": "explorer", "label": "广撒网", "detail": "什么都想学一点"})

    if stats["total_reviews"] >= 100:
        tags.append({"key": "reviewer", "label": "复习控", "detail": "全年复习记录至少 100 次"})
    if stats["total_seconds"] >= 3600 * 20:
        tags.append({"key": "marathon", "label": "长跑选手", "detail": "累计投入至少 20 小时"})
    if stats["total_submissions"] >= 300:
        tags.append({"key": "grinder", "label": "刷题机器", "detail": "提交次数 300+"})
    if stats["favorites"] >= 20:
        tags.append({"key": "collector", "label": "收藏家", "detail": "攒了一堆好东西"})
    if stats["gym"]["total"] >= 10:
        tags.append({"key": "athlete", "label": "自律运动派", "detail": "学习和锻炼都没落下"})
    return tags


def build_annual_report(
    year: str | None = None,
    db_paths: list[Path] | None = None,
    *,
    gym_username: str | None = None,
) -> dict:
    """按上海业务年汇总。日历按库累加当日活跃来源数，时长仅来自心跳。

    题目、章节按浏览或完成事件去重计目标数，模块与小时分布按事件计。
    提交和复习各自计活跃，不额外构造浏览或时长。
    """
    year = str(year or server_runtime.business_now().year)
    prefix = f"{year}-%"
    paths = _db_paths(db_paths)

    daily: dict[str, int] = defaultdict(int)
    daily_seconds: Counter[str] = Counter()
    hours: Counter[int] = Counter()
    modules: Counter[str] = Counter()
    keywords: Counter[str] = Counter()
    totals = {"seconds": 0, "problems": 0, "contents": 0, "favorites": 0, "mock_exams": 0}
    daily_submissions: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "ac": 0})
    daily_reviews: Counter[str] = Counter()
    subs_fastest: int | None = None
    langs: Counter[str] = Counter()
    stability: list[float] = []
    difficulty: list[float] = []
    firsts: dict[str, str | None] = {
        "first_view": None, "first_ac": None, "first_favorite": None,
        "first_review": None, "first_gym": None,
    }
    latest_activity: dict | None = None

    for path in paths:
        conn = _connect(path)
        if conn is None:
            continue
        try:
            def record_first(key: str, stamp: str | None) -> None:
                if stamp and (firsts[key] is None or stamp < firsts[key]):
                    firsts[key] = stamp

            # 每个来源每天最多计一次。旧库尚未建立学习视图时仍可读取原表。
            views = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='view'")}
            problems = "hot100_study_events" if "hot100_study_events" in views else "study_events"
            contents = "library_events" if "library_events" in views else "content_events"
            for table, module, target, metric in (
                (problems, "'hot100'", "problem_id", "problems"),
                (contents, "module_id", "content_id", "contents"),
            ):
                try:
                    days = set()
                    targets = set()
                    for row in conn.execute(
                            f"SELECT study_date, {module}, {target}, action, {_local_time('studied_at')} "
                            f"FROM {table} WHERE study_date LIKE ? AND action IN ('view', 'complete')", (prefix,)):
                        day, module_id, target_id, action, stamp = row
                        days.add(day)
                        targets.add(target_id)
                        if module_id:
                            modules[module_id] += 1
                        if stamp:
                            hours[int(stamp[11:13])] += 1
                            if action == "view":
                                record_first("first_view", stamp)
                    totals[metric] += len(targets)
                    for day in days:
                        daily[day] += 1
                except sqlite3.Error:
                    pass

            try:
                for day, seconds in conn.execute(
                        "SELECT study_date, SUM(seconds) FROM study_duration "
                        "WHERE study_date LIKE ? AND seconds > 0 GROUP BY study_date", (prefix,)):
                    daily[day] += 1
                    daily_seconds[day] += int(seconds)
            except sqlite3.Error:
                pass

            # 搜索高频词
            try:
                for row in conn.execute(
                        "SELECT keyword, COUNT(*) AS n FROM search_events "
                        "WHERE search_date LIKE ? GROUP BY keyword", (prefix,)):
                    keywords[str(row[0])] += int(row[1])
            except sqlite3.Error:
                pass

            try:
                totals["mock_exams"] += conn.execute(
                    "SELECT COUNT(*) FROM mock_exam_records WHERE exam_date LIKE ?", (prefix,)).fetchone()[0]
            except sqlite3.Error:
                pass

            try:
                count, first = conn.execute(
                    f"SELECT COUNT(*), MIN(stamp) FROM (SELECT {_local_time('created_at')} AS stamp "
                    "FROM favorites) WHERE stamp LIKE ?", (prefix,)).fetchone()
                totals["favorites"] += count
                record_first("first_favorite", first)
            except sqlite3.Error:
                pass

            # 提交包含两套题库的原生判题；迁出的手写题已归入 library_events。
            primary = "hot100_current_submissions" if "hot100_current_submissions" in views else "submissions"
            submission_days = set()
            for source in (
                f"SELECT status, lang, runtime_ms, submitted_at FROM {primary}",
                "SELECT status, language AS lang, runtime_ms, submitted_at FROM supplement_submissions",
                "SELECT CASE accepted WHEN 1 THEN 'ac' ELSE 'wa' END AS status, language AS lang, "
                "NULL AS runtime_ms, strftime('%Y-%m-%dT%H:%M:%SZ', submitted_at) AS submitted_at "
                "FROM acm_submissions WHERE problem_key GLOB 'hot200-*'",
            ):
                try:
                    for day, status, lang, count, fastest, first in conn.execute(
                            f"WITH attempts AS (SELECT status, lang, runtime_ms, {_local_time('submitted_at')} "
                            f"AS stamp FROM ({source})) "
                            "SELECT substr(stamp,1,10), status, lang, COUNT(*), MIN(runtime_ms), MIN(stamp) "
                            "FROM attempts WHERE stamp LIKE ? GROUP BY 1, 2, 3", (prefix,)):
                        submission_days.add(day)
                        daily_submissions[day]["total"] += count
                        if lang and lang.strip():
                            langs[lang.strip().lower()] += count
                        if status == "ac":
                            daily_submissions[day]["ac"] += count
                            record_first("first_ac", first)
                            if fastest is not None and (subs_fastest is None or fastest < subs_fastest):
                                subs_fastest = fastest
                except sqlite3.Error:
                    pass
            for day in submission_days:
                daily[day] += 1

            # 全部评分日志计次数；每个目标只用年内最后一次评分后的状态。
            try:
                review_days = set()
                for stamp, rank, next_s, next_d in conn.execute(
                        f"WITH logs AS (SELECT id, target_type, target_id, {_local_time('reviewed_at')} AS stamp, "
                        "next_stability, next_difficulty FROM review_logs) "
                        "SELECT stamp, ROW_NUMBER() OVER (PARTITION BY target_type, target_id "
                        "ORDER BY stamp DESC, id DESC), next_stability, next_difficulty "
                        "FROM logs WHERE stamp LIKE ?", (prefix,)):
                    daily_reviews[stamp[:10]] += 1
                    review_days.add(stamp[:10])
                    record_first("first_review", stamp)
                    if rank == 1:
                        stability.append(float(next_s))
                        difficulty.append(float(next_d))
                for day in review_days:
                    daily[day] += 1
            except sqlite3.Error:
                pass

            # 按上海钟点比较最晚打开时间
            try:
                row = conn.execute(
                    f"SELECT activity_date, {_local_time('latest_at')} AS local_at, target_type, target_title "
                    "FROM daily_latest_activity WHERE activity_date LIKE ? "
                    "AND local_at IS NOT NULL ORDER BY substr(local_at,12,8) DESC, activity_date ASC LIMIT 1", (prefix,)).fetchone()
                if row and (latest_activity is None or str(row[1])[11:19] > latest_activity["clock"]):
                    latest_activity = {
                        "date": str(row[0]), "clock": str(row[1])[11:19],
                        "type": str(row[2]), "title": str(row[3] or ""),
                    }
            except sqlite3.Error:
                pass
        finally:
            conn.close()

    # 体育馆（独立库）
    gym = {"total": 0, "favorite_slot": None, "venue": None, "success_rate": None}
    gym_db = DB_PATH.parent / "gym.db"
    # An explicit study scope cannot imply ownership of shared gym rows.
    if (gym_username is not None or db_paths is None) and gym_db.exists():
        try:
            query = "SELECT status, venue, result, created_at FROM gym_jobs WHERE created_at LIKE ?"
            args = [prefix]
            if gym_username is not None:
                query += " AND created_by = ?"
                args.append(gym_username)
            with closing(sqlite3.connect(gym_db.resolve().as_uri() + "?mode=ro", uri=True)) as gconn:
                gconn.row_factory = sqlite3.Row
                rows = gconn.execute(query, args).fetchall()
            succeeded = [r for r in rows if r["status"] == "succeeded"]
            gym["total"] = len(succeeded)
            if rows:
                gym["success_rate"] = round(len(succeeded) / len(rows) * 100)
            slots: Counter[str] = Counter()
            venues: Counter[str] = Counter()
            for r in succeeded:
                venues[str(r["venue"])] += 1
                try:
                    slot = json.loads(r["result"] or "{}").get("actual_slot")
                    if slot:
                        slots[str(slot)] += 1
                except Exception:  # noqa: BLE001
                    pass
            if slots:
                gym["favorite_slot"] = slots.most_common(1)[0][0]
                gym["favorite_slot_count"] = slots.most_common(1)[0][1]
            if venues:
                gym["venue"] = venues.most_common(1)[0][0]
            if succeeded:
                firsts["first_gym"] = str(min(str(r["created_at"]) for r in succeeded))
        except sqlite3.Error:
            pass

    # 连续学习天数
    sorted_days = sorted(daily)
    longest_streak = 0
    current = 0
    prev: date_cls | None = None
    for day in sorted_days:
        try:
            d = date_cls.fromisoformat(day)
        except ValueError:
            continue
        if prev is not None and (d - prev).days == 1:
            current += 1
        else:
            current = 1
        longest_streak = max(longest_streak, current)
        prev = d

    totals["seconds"] = sum(daily_seconds.values())
    submissions = sum(day["total"] for day in daily_submissions.values())
    subs_ac = sum(day["ac"] for day in daily_submissions.values())
    stats = {
        "daily_seconds": dict(sorted(daily_seconds.items())),
        "daily_submissions": dict(sorted(daily_submissions.items())),
        "daily_reviews": dict(sorted(daily_reviews.items())),
        "active_days": len(sorted_days),
        "total_seconds": totals["seconds"],
        "total_hours": round(totals["seconds"] / 3600, 1),
        "total_problems": totals["problems"],
        "total_contents": totals["contents"],
        "total_submissions": submissions,
        "total_reviews": sum(daily_reviews.values()),
        "favorites": totals["favorites"],
        "mock_exams": totals["mock_exams"],
        "hour_histogram": dict(sorted(hours.items())),
        "module_count": len(modules),
        "module_events": sum(modules.values()),
        "module_distribution": dict(modules.most_common(20)),
        "search_count": sum(keywords.values()),
        "keyword_count": len(keywords),
        "top_keywords": [{"keyword": k, "count": n} for k, n in keywords.most_common(20)],
        "gym": gym,
        "submission_stats": {
            "total": submissions,
            "ac": subs_ac,
            "ac_rate": round(subs_ac / submissions * 100) if submissions else None,
            "fastest_ms": subs_fastest,
            "languages": [{"name": k[:1].upper() + k[1:], "count": n}
                          for k, n in langs.most_common(5)],
        },
        "memory_stats": {
            "cards": len(stability),
            "avg_stability": round(sum(stability) / len(stability), 1) if stability else None,
            "max_stability": round(max(stability), 1) if stability else None,
            "avg_difficulty": round(sum(difficulty) / len(difficulty), 2) if difficulty else None,
        },
    }
    # 模块 id → 友好标题（书架 manifest 里的 title）
    try:
        from interview_forge.services.catalog import load_library_manifest
        manifest = load_library_manifest()
        titles = {str(m.get("id")): str(m.get("title") or m.get("id"))
                  for m in manifest.get("modules", [])}
        stats["module_titles"] = {k: titles.get(k, k) for k in stats["module_distribution"]}
    except Exception:  # noqa: BLE001
        stats["module_titles"] = {}

    stats["persona"] = _persona(stats)
    stats["longest_streak"] = longest_streak
    stats["daily_calendar"] = dict(sorted(daily.items()))
    stats["firsts"] = firsts
    stats["latest_activity"] = latest_activity
    stats["year"] = year
    stats["scope"] = {
        "calendar": "calendar_year",
        "timezone": "Asia/Shanghai",
        "start": f"{year}-01-01",
        "end": f"{year}-12-31",
        "active_day_sources": [
            "view",
            "complete",
            "study_duration",
            "submission",
            "review",
        ],
        "module_events": "view_and_complete_event_rows",
        "distinct_targets": {
            "problems": int(stats["total_problems"]),
            "contents": int(stats["total_contents"]),
            "modules": int(stats["module_count"]),
        },
    }
    return stats
