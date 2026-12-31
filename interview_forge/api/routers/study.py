"""Learning, review, dashboard, export and submission routes."""
from __future__ import annotations

import copy
import os
import time
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from interview_forge.ai.ai_coach import ai_capability, get_ai_quota
from interview_forge.api.support import async_require_user, error_response, invalidate_dashboard, invalidate_learning, json_response, require_admin, require_user, service_error, user_db
from interview_forge.services.auth import effective_ai_daily_limit, get_fsrs_desired_retention
from interview_forge.services.annual_report import build_annual_report
from interview_forge.services.favorites import (
    favorite_ids, favorite_stats, list_favorites, remove_favorite, toggle_favorite,
)
from interview_forge.services.submissions import record_submission, submissions_for_problem
from interview_forge.observability.logging import log_event
from interview_forge.services.study import (
    record_study_duration,
    record_search,
    report_summary,
    complete_content, complete_round, daily_data, dashboard_cached, export_data,
    export_database_snapshot, get_settings, library_data, mock_exam,
    pin_problem_for_tomorrow, pick_problem,
    problem_marks, problem_progress, set_mark, set_setting, today_plan, weaklist,
    get_mock_session, save_mock_session, clear_mock_session,
)
from interview_forge.analytics.cache import analytics_cached
from interview_forge.runtime import shared
from interview_forge.runtime.cache import bootstrap_cache
from interview_forge.ai.config_store import AI_CONFIG_DB_PATH
from interview_forge.core.runtime import server_runtime

router = APIRouter()


def _handled(exc: BaseException, *, write: bool = False):
    return service_error(exc, write=write) or error_response("服务暂时不可用", 500)


def _user(request: Request):
    return require_user(request)


def _failure_category(exc: BaseException) -> str:
    """Return a bounded, non-sensitive category for study endpoint telemetry."""
    name = type(exc).__name__.lower()
    module = type(exc).__module__.lower()
    if module == "sqlite3" or module.startswith("sqlite3.") or "sqlite" in name:
        return "database_error"
    if isinstance(exc, (KeyError, TypeError, ValueError)):
        return "validation_error"
    return "service_error"


def _user_label(user) -> str:
    try:
        return str(user["username"])[:64]
    except (KeyError, IndexError, TypeError):
        return ""


def _log_study_failure(request: Request, user, endpoint: str, started: float,
                       exc: BaseException, response) -> None:
    """Record only routing metadata; never include exception text or payloads."""
    try:
        log_event(
            "study_endpoint_failed",
            module="api.study",
            endpoint=endpoint,
            username=_user_label(user),
            status=int(getattr(response, "status_code", 500)),
            error_category=_failure_category(exc),
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
            request_id=str(getattr(request.state, "request_id", ""))[:96],
        )
    except Exception:
        # Telemetry must never turn a controlled service response into a 500.
        return


@router.get("/api/bootstrap")
def bootstrap(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    started = time.perf_counter()
    db = user_db(user)
    # Read the raw scope so lightweight Request doubles that omit
    # ``query_string`` (used by worker-cache tests) still work.
    raw_query = (request.scope.get("query_string") or b"").decode("latin-1")
    compact = any(
        part.partition("=")[0] == "compact" and part.partition("=")[2].lower() in ("1", "true", "yes")
        for part in raw_query.split("&")
        if part
    )
    cache_key = (str(Path(db).resolve()), str(user["username"]), str(user["role"]),
                 server_runtime.now_iso()[:10], "compact" if compact else "full") if shared.enabled() else ()
    def signature():
        config_path = Path(os.environ.get("INTERVIEW_FORGE_AI_CONFIG_DB") or AI_CONFIG_DB_PATH)
        return (shared.db_signature(db), shared.db_signature(Path(server_runtime.AUTH_DB_PATH)),
                shared.db_signature(config_path))
    before = signature() if shared.enabled() else ()
    if shared.enabled():
        cached = bootstrap_cache.get(cache_key, before)
        if cached is not None:
            return json_response(copy.deepcopy(cached))
    try:
        payload = {
            "dashboard": dashboard_cached(db),
            "daily": daily_data(db),
            "settings": get_settings(db),
        }
    except BaseException as exc:
        response = _handled(exc)
        _log_study_failure(request, user, "/api/bootstrap", started, exc, response)
        return response

    # AI capability/quota is optional metadata.  A provider/configuration
    # failure must not hide the core learning dashboard.
    unavailable_capability = {
        "visible": True,
        "can_analyze": False,
        "status": "unavailable",
        "message": "AI 状态暂时不可用，仍可使用规则分析。",
    }
    capability = unavailable_capability
    try:
        limit = effective_ai_daily_limit(user)
        resolved_capability = ai_capability(str(user["username"]), str(user["role"]), limit)
        resolved_capability["quota"] = get_ai_quota(db, str(user["role"]), daily_limit=limit)
        capability = resolved_capability
    except BaseException as exc:
        capability = unavailable_capability
        log_event(
            "study_optional_capability_failed",
            module="api.study",
            endpoint="/api/bootstrap",
            username=_user_label(user),
            status=200,
            error_category=_failure_category(exc),
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
            request_id=str(getattr(request.state, "request_id", ""))[:96],
        )
    payload["capabilities"] = {"ai_coach": capability}
    # The cockpit only needs the headline summary plus the first few due items;
    # the full dashboard/daily payload is ~100 KB of practice history it never
    # renders.  Returning a compact shape for `?compact=1` keeps first paint
    # light on slow links while /index.html keeps receiving the full payload.
    if compact:
        dashboard = payload.get("dashboard") or {}
        daily = payload.get("daily") or {}
        payload["dashboard"] = {
            "summary": (dashboard.get("summary") if isinstance(dashboard, dict) else {}) or {},
            "language_summary": (dashboard.get("language_summary") if isinstance(dashboard, dict) else {}) or {},
        }
        payload["daily"] = {
            "today": daily.get("today") if isinstance(daily, dict) else None,
            "summary": (daily.get("summary") if isinstance(daily, dict) else {}) or {},
            "problems": list((daily.get("problems") if isinstance(daily, dict) else None) or [])[:3],
        }
    if shared.enabled() and capability is not unavailable_capability and signature() == before:
        bootstrap_cache.put(cache_key, before, copy.deepcopy(payload))
    return json_response(payload)


@router.get("/api/dashboard")
def dashboard(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(dashboard_cached(user_db(user)))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/problem/{problem_id}/progress")
def problem_progress_get(problem_id: int, request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(problem_progress(problem_id, user_db(user)))
    except ValueError as exc:
        return error_response(str(exc), 400)
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/library")
def library(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(library_data(user_db(user)))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/daily")
def daily(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(daily_data(user_db(user), module_id=request.query_params.get("module", "")))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/settings")
def settings_get(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(get_settings(user_db(user)))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/pick")
def pick(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(pick_problem(db_path=user_db(user), randomize=request.query_params.get("random") == "1",
                                          category=request.query_params.get("category", ""),
                                          difficulty=request.query_params.get("difficulty", "")))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/mock")
def mock(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        try:
            # 默认 5 题 / 60 分钟，与前端「限时模拟」的默认设置保持一致
            # （一场模拟约等于 5 题 60 分钟，贴近真实面试节奏）。
            count = max(1, min(int(request.query_params.get("count", "5") or "5"), 50))
        except ValueError as exc:
            raise ValueError("count 必须是整数") from exc
        try:
            recent_days = int(request.query_params.get("days", "3") or "3")
        except ValueError as exc:
            raise ValueError("days 必须是整数") from exc
        return json_response(mock_exam(
            count=count,
            category=request.query_params.get("category", ""),
            difficulty=request.query_params.get("difficulty", ""),
            scope=request.query_params.get("scope", ""),
            recent_days=recent_days,
            avoid_repeat=request.query_params.get("avoid", "1") != "0",
            language=request.query_params.get("language", ""),
            preview=request.query_params.get("preview", "0") == "1",
            db_path=user_db(user),
        ))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/mock/session")
def mock_session_get(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(get_mock_session(user_db(user)))
    except BaseException as exc:
        return _handled(exc)


@router.post("/api/mock/session")
async def mock_session_save(request: Request):
    return await _write_json(request, lambda payload, db: save_mock_session(payload, db))


@router.delete("/api/mock/session")
async def mock_session_delete(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        db = user_db(user)
        return json_response(await run_in_threadpool(clear_mock_session, db))
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/plan")
def plan(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    started = time.perf_counter()
    try:
        try:
            count = max(1, min(int(request.query_params.get("count", "3") or "3"), 20))
        except ValueError as exc:
            raise ValueError("count 必须是整数") from exc
        return json_response(today_plan(user_db(user), count=count, randomize=request.query_params.get("random") == "1"))
    except BaseException as exc:
        response = _handled(exc)
        _log_study_failure(request, user, "/api/plan", started, exc, response)
        return response


@router.get("/api/marks")
def marks_list(request: Request):
    """读取某模块下的题目标记（marks 表，target_type=content），供私有题库卡片回填状态。"""
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        prefix = str(request.query_params.get("module", "") or "")
        db = user_db(user)
        like = (prefix + ":%") if prefix else "%"
        conn = server_runtime.connect(db)
        try:
            rows = conn.execute(
                "SELECT target_id, mark FROM marks WHERE target_type='content' AND target_id LIKE ?",
                (like,),
            ).fetchall()
        finally:
            conn.close()
        out: dict[str, str] = {}
        for row in rows:
            tid = str(row["target_id"])
            out[tid.split(":", 1)[1] if ":" in tid else tid] = str(row["mark"])
        return json_response({"marks": out})
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/weaklist")
def weak_list(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(weaklist(user_db(user)))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/submissions")
def submissions(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        try:
            problem_id = int(request.query_params.get("problem_id", ""))
        except ValueError as exc:
            raise ValueError("缺少合法 problem_id") from exc
        return json_response({"problem_id": problem_id, "items": submissions_for_problem(problem_id, db_path=user_db(user))})
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/export")
def export(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    db = user_db(user)
    kind = request.query_params.get("kind", "")
    if kind == "db":
        try:
            body = export_database_snapshot(db)
            return Response(content=body, media_type="application/octet-stream",
                            headers={"Content-Disposition": 'attachment; filename="hot100-study.db"', "Cache-Control": "no-store"})
        except BaseException as exc:
            return _handled(exc, write=True)
    try:
        content_type, filename, data = export_data(kind, db)
        ascii_name = {"anki": "hot100-anki.csv", "weak": "hot100-weak.md", "records": "hot100-records.json"}.get(kind, "export.txt")
        disposition = f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}'
        return Response(content=data.encode("utf-8"), media_type=content_type, headers={"Content-Disposition": disposition, "Cache-Control": "no-store"})
    except BaseException as exc:
        return _handled(exc)


@router.post("/api/complete")
async def complete(request: Request):
    return await _write_json(
        request,
        lambda p, db: complete_round(
            int(p["problem_id"]), db, p.get("rating", 3), get_fsrs_desired_retention(),
            lang=p.get("lang") or "",
        ),
    )


@router.post("/api/content/complete")
async def content_complete(request: Request):
    return await _write_json(
        request,
        lambda p, db: complete_content(
            str(p["module_id"]), str(p["content_id"]), db,
            p.get("rating", 3), get_fsrs_desired_retention(),
            **({"language": p["language"]} if p.get("language") else {}),
        ),
    )


@router.post("/api/mark")
async def mark(request: Request):
    return await _write_json(request, lambda p, db: set_mark(str(p["target_type"]), str(p["target_id"]), str(p.get("mark", "")), db))


@router.get("/api/favorites")
async def favorites_list(request: Request):
    """收藏中心数据：条目列表 + 按模块统计（供筛选胶囊显示计数）。"""
    # async_require_user 返回 (user, denied) 二元组，必须解包：
    # 直接赋值会把元组当 user 传给 user_db()，触发 TypeError 后被
    # service_error 转成 400「请求参数不正确」，造成收藏页读取失败。
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied

    def load():
        module_id = str(request.query_params.get("module", "") or "")
        target_type = str(request.query_params.get("type", "") or "")
        db = user_db(user)
        return {
            "items": list_favorites(module_id=module_id, target_type=target_type, db_path=db),
            "stats": favorite_stats(db_path=db),
            "ids": favorite_ids(db_path=db),
        }

    try:
        return json_response(await run_in_threadpool(load))
    except Exception as exc:  # noqa: BLE001
        return service_error(exc) or error_response("读取收藏失败", status=500)


@router.post("/api/favorites/toggle")
async def favorites_toggle(request: Request):
    return await _write_json(
        request,
        lambda p, db: toggle_favorite(
            str(p["target_type"]), str(p["target_id"]),
            module_id=str(p.get("module_id", "")),
            module_title=str(p.get("module_title", "")),
            title=str(p.get("title", "")),
            url=str(p.get("url", "")),
            db_path=db,
        ),
    )


@router.post("/api/favorites/remove")
async def favorites_remove(request: Request):
    return await _write_json(
        request,
        lambda p, db: remove_favorite(str(p["target_type"]), str(p["target_id"]), db),
    )


@router.post("/api/settings")
async def settings_set(request: Request):
    return await _write_json(request, lambda p, db: set_setting(str(p.get("key", "")), str(p.get("value", "")), db))


@router.post("/api/submit")
async def submit(request: Request):
    def operation(p, db):
        return record_submission(problem_id=int(p["problem_id"]), status=str(p["status"]), lang=p.get("lang") or "",
                                 runtime_ms=p.get("runtime_ms"), memory_kb=p.get("memory_kb"),
                                 source=str(p.get("source", "manual")), db_path=db)
    return await _write_json(request, operation)


@router.post("/api/plan/pin")
async def plan_pin(request: Request):
    def operation(p, db):
        pid = int(p.get("problem_id", 0))
        return pin_problem_for_tomorrow(pid, db)
    return await _write_json(request, operation)


async def _write_json(request: Request, operation):
    from interview_forge.api.support import read_json
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        db = user_db(user)
        result = await run_in_threadpool(operation, payload, db)
        invalidate_learning(db)
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/report/annual")
def report_annual(request: Request, year: str | None = None):
    """个人年度报告：默认统计当前用户自己的学习库。"""
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        report = build_annual_report(
            year=year, db_paths=[user_db(user)], gym_username=str(user["username"]),
        )
        return json_response(report, headers={"Cache-Control": "private, no-store"})
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/report/summary")
def report_summary_get(request: Request, year: str | None = None):
    """全站年度汇总（跨所有用户库），仅管理员可用。"""
    user, denied = require_admin(request)
    if denied is not None:
        return denied
    try:
        return json_response(report_summary(year=year))
    except BaseException as exc:
        return _handled(exc)


@router.post("/api/study/duration")
async def study_duration(request: Request):
    """学习时长心跳：前端每 30 秒上报一次。"""
    return await _write_json(
        request,
        lambda p, db: record_study_duration(
            str(p.get("target_type", "")),
            str(p.get("target_id", "")),
            int(p.get("seconds", 0) or 0),
            p.get("module_id") or None,
            db,
        ),
    )


@router.post("/api/search/events")
async def search_events(request: Request):
    """搜索关键词埋点。"""
    return await _write_json(
        request,
        lambda p, db: record_search(
            str(p.get("keyword", "")),
            p.get("result_count"),
            str(p.get("source", "global")),
            db,
        ),
    )

# Dedicated content-backed projections; Hot 100 routes retain their original scope.
from interview_forge.services import hot200 as hot200_service


def _hot200_read(request, operation):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        return json_response(operation(user_db(user)))
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/hot200-extra/bootstrap")
def hot200_bootstrap(request: Request):
    return _hot200_read(request, hot200_service.snapshot)


@router.get("/api/hot200-extra/problem/{problem_id}/progress")
def hot200_progress(request: Request, problem_id: int):
    return _hot200_read(request, lambda db: hot200_service.progress(db, problem_id))


@router.get("/api/company-solutions/problem/{problem_id}/progress")
def company_solution_progress_route(request: Request, problem_id: int):
    from interview_forge.services.study import company_solution_progress

    return _hot200_read(request, lambda db: company_solution_progress(problem_id, db))


@router.get("/api/hot200-extra/plan")
def hot200_plan(request: Request):
    return _hot200_read(request, lambda db: hot200_service.plan(db,request.query_params.get("random")=="1"))


@router.post("/api/hot200-extra/plan/pin")
async def hot200_pin(request: Request):
    return await _write_json(request, lambda p, db: hot200_service.pin(db,int(p["problem_id"])))


@router.get("/api/hot200-extra/mock")
def hot200_mock(request: Request):
    return _hot200_read(request, lambda db: hot200_service.mock(db,request.query_params))


@router.get("/api/hot200-extra/export")
def hot200_export(request: Request):
    user, denied = _user(request)
    if denied is not None:
        return denied
    try:
        kind=request.query_params.get("kind","")
        value, ext=hot200_service.export(user_db(user),kind)
        return Response(value,media_type={"json":"application/json","csv":"text/csv","txt":"text/plain"}[ext],
                        headers={"Content-Disposition":f'attachment; filename="hot200-{kind}.{ext}"'})
    except BaseException as exc:
        return _handled(exc)
