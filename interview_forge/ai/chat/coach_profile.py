"""Learner-only Hot100 aggregates. Never load source code, text notes or other accounts."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from interview_forge.ai.chat import coach_access, coach_client, coach_revocations
from interview_forge.ai.errors import AIServiceError
from interview_forge.ai.tools.builtins.problem import public_hot100_problem
from interview_forge.core.problem_catalog import PROBLEM_BY_ID
from interview_forge.core.runtime import server_runtime
from interview_forge.services import study
from interview_forge.services.auth import connect_auth
from interview_forge.services.learning_owner import checked_path

QUERY = re.compile(r"请解读我的近(1|7|30)天学习画像[，,]可用(0|[1-9][0-9]{0,3})分钟[。！？.!?]?")
ERRORS = ("boundary", "logic", "implementation", "complexity", "syntax")
# Suggested learning paths, not inferred prerequisites or personal diagnoses.
PARENTS = {
    "普通数组": (), "哈希表": ("普通数组",), "双指针": ("普通数组",),
    "滑动窗口": ("双指针", "哈希表"), "子串": ("滑动窗口",),
    "矩阵": ("普通数组",), "链表": ("双指针",), "二叉树": ("链表", "栈"),
    "图论": ("二叉树", "矩阵"), "回溯": ("二叉树",),
    "二分查找": ("普通数组",), "栈": ("普通数组",), "堆": ("二叉树",),
    "贪心": ("普通数组",), "动态规划": ("普通数组",),
    "多维动态规划": ("动态规划", "矩阵"), "技巧": ("哈希表", "双指针"),
}


def options(days, minutes) -> tuple[int, int]:
    if type(days) is not int or days not in (1, 7, 30) or type(minutes) is not int or not 0 <= minutes <= 1440:
        raise ValueError("请选择 1、7 或 30 天，时间限 0 到 1440 分钟。")
    return days, minutes


def query(message: str) -> tuple[int, int] | None:
    match = QUERY.fullmatch(message)
    return options(*map(int, match.groups())) if match else None


def _conflict():
    return AIServiceError("learning_changed", "授权或记录已更新，请重新打开学习面板。", status=409)


def _owner(db, owner_id: int, path: Path, *, enabling=False):
    row = db.execute(
        """SELECT u.username,g.grant_id,p.revision FROM users u
           JOIN coach_learning_grants g ON g.user_id=u.id
           LEFT JOIN coach_profile_access p ON p.grant_id=g.grant_id
           WHERE u.id=? AND u.is_active=1""", (owner_id,),
    ).fetchone()
    if row is None or checked_path(owner_id, row["username"], gate=db).resolve() != path.resolve():
        raise coach_access.denied()
    if coach_revocations.blocked(path, row["grant_id"], row["revision"]):
        raise coach_access.denied()
    if not enabling and row["revision"] is None:
        raise AIServiceError("profile_consent_required", "请在「记忆与授权」中单独开启学习画像。", status=403)
    return row


def enable(owner_id: int, path: Path, gate: str) -> None:
    if not coach_client.new_sessions_use_coach():
        raise coach_client.unavailable()
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = _owner(db, owner_id, path, enabling=True)
        if gate != coach_access.profile_gate(row["grant_id"]):
            raise _conflict()
        db.execute("INSERT INTO coach_profile_access VALUES(?,?) ON CONFLICT(grant_id) DO NOTHING",
                   (row["grant_id"], uuid4().hex))


def _authorize(db, owner_id, path, revision):
    owner = _owner(db, owner_id, path)
    if revision != owner["revision"]:
        raise _conflict()
    return owner["grant_id"]


def remember(owner_id: int, path: Path, body: dict, *, delete: bool) -> bool:
    """CAS protects against delayed browser writes and withdrawal followed by re-grant."""
    keys = {"revision", "problem_id", "date"} | (set() if delete else {"completion", "error"})
    if set(body) != keys:
        raise ValueError("请只提供指定的学习标签。")
    pid, day = body["problem_id"], body["date"]
    # Retired exercises can still have personal labels. Allow the owner to
    # delete an existing label, never to add new evidence for an old id.
    if type(pid) is not int or (pid not in PROBLEM_BY_ID and not (delete and 9001 <= pid <= 9010)) or not isinstance(day, str):
        raise ValueError("请选择本人有提交记录的题目和日期。")
    completion, error = body.get("completion"), body.get("error")
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        grant_id = _authorize(db, owner_id, path, body["revision"])
        key = (grant_id, pid, day)
        prior = db.execute("""SELECT completion,error FROM coach_profile_memory
                              WHERE grant_id=? AND problem_id=? AND study_date=?""", key).fetchone()
        if delete:
            if not prior:
                raise _conflict()
            db.execute("DELETE FROM coach_profile_memory WHERE grant_id=? AND problem_id=? AND study_date=?", key)
        else:
            if (completion not in ("none", "independent", "assisted") or error not in ("none", *ERRORS)
                    or completion == error == "none"):
                raise ValueError("请选择完成方式或错因。")
            today = server_runtime.business_now().date()
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day) or day > today.isoformat():
                raise ValueError("请选择有效的提交日。")
            with closing(server_runtime.connect(path)) as learning:
                evidence = {r[0] for r in learning.execute(
                    """SELECT DISTINCT status FROM hot100_current_submissions
                       WHERE problem_id=? AND date(submitted_at,'+8 hours')=?""", (pid, day))}
            if (completion != "none" and "ac" not in evidence) or (error != "none" and "wa" not in evidence):
                raise ValueError("完成方式需要当天通过的提交，错因需要当天未通过的提交。")
            if prior and tuple(prior) == (completion, error):
                return False
            db.execute("""INSERT INTO coach_profile_memory VALUES (?,?,?,?,?)
                          ON CONFLICT(grant_id,problem_id,study_date) DO UPDATE
                          SET completion=excluded.completion,error=excluded.error""", (*key, completion, error))
        db.execute("UPDATE coach_profile_access SET revision=? WHERE grant_id=?", (uuid4().hex, grant_id))
        if prior:
            # A correction must not allow a previous summary to become future model context.
            db.execute("""UPDATE coach_learning_sessions SET revoked_at=CURRENT_TIMESTAMP
                          WHERE grant_id=? AND revoked_at IS NULL
                          AND session_id IN (SELECT session_id FROM coach_profile_sessions)""", (grant_id,))
        coach_revocations.invalidate(db, owner_id, body["revision"])
        return bool(prior)


def check_revision(db, grant_id: str, revision: str) -> None:
    if not db.execute("SELECT 1 FROM coach_profile_access WHERE grant_id=? AND revision=?",
                      (grant_id, revision)).fetchone():
        raise _conflict()


def bind(db, grant_id: str, revision: str, sid: str) -> None:
    check_revision(db, grant_id, revision)
    db.execute("INSERT INTO coach_profile_sessions VALUES (?) ON CONFLICT DO NOTHING", (sid,))


def _evidence(path, today, first):
    # All facts and FSRS cards share one SQLite snapshot. Read only aggregated
    # results from the site's native + synced submission view, never ACM code.
    with closing(server_runtime.connect(path)) as db:
        db.execute("BEGIN")
        rows = db.execute(
            """SELECT problem_id,date(submitted_at,'+8 hours') AS day,COUNT(*) AS total,
                      SUM(status='ac') AS passed FROM hot100_current_submissions
               WHERE date(submitted_at,'+8 hours') BETWEEN ? AND ?
               GROUP BY problem_id,day ORDER BY day DESC,problem_id""", (first, today)).fetchall()
        goal = db.execute("SELECT value FROM settings WHERE key='daily_goal_rounds'").fetchone()
        marks = {int(r[0]) for r in db.execute(
            "SELECT target_id FROM marks WHERE target_type='problem' AND mark='weak'") if r[0].isdigit()}
        progress = study._ac_problem_progress_from_connection(db)
        cards = {("problem", r[0]): r[1] for r in db.execute(
            "SELECT target_id,due_date FROM learning_review_cards WHERE target_type='problem'")}
        dates = {pid: study.problem_due_date(pid, item, cards) for pid, item in progress.items()
                 if pid in PROBLEM_BY_ID and item["rounds"] > 0}
    due = {pid: day for pid, day in dates.items() if day <= today}
    return rows, int(goal[0]) if goal else 0, marks, progress, due


def _problem(pid: int) -> dict:
    problem = PROBLEM_BY_ID[pid]
    return {"problem_id": pid, "title": problem["title"], "topic": problem["category"],
            "url": "/" + public_hot100_problem(pid)["local_url"]}


def _plan(goal, minutes, today_ac, due, missed, weak, progress):
    def order(pid):
        return (pid not in due, due.get(pid, ""), -missed[pid], pid not in weak,
                pid in progress, PROBLEM_BY_ID[pid]["difficulty"] != "简单", pid)

    def describe(pid):
        reason = "due" if pid in due else "weak" if missed[pid] else "practice"
        return {**_problem(pid), "reason": reason, "due_date": due.get(pid),
                "misses": missed[pid], "marked": pid in weak, "minutes": 10 if pid in due else 15}

    candidates = sorted(PROBLEM_BY_ID, key=order)
    available = [pid for pid in candidates if pid in due or pid not in today_ac]
    remaining = max(0, (goal or 3) - len(today_ac))
    plan, left = [], minutes
    for pid in available:
        if len(plan) >= min(6, remaining):
            break
        item = describe(pid)
        if minutes and left < item["minutes"]:
            if left > 0:
                plan.append({**item, "minutes": left, "preview_only": True})
            break
        plan.append(item)
        left -= item["minutes"]
    return describe((available or candidates)[0]), plan


def snapshot(owner_id: int, path: Path, days: int, minutes: int) -> dict:
    options(days, minutes)
    with closing(connect_auth()) as gate:
        gate.execute("BEGIN")
        owner = _owner(gate, owner_id, path)
        notes = [dict(row) for row in gate.execute(
            """SELECT problem_id,study_date AS date,completion,error FROM coach_profile_memory
               WHERE grant_id=? ORDER BY study_date DESC,problem_id""", (owner["grant_id"],))]
    day = server_runtime.business_now().date()
    today = day.isoformat()
    first = (day - timedelta(days=days * 2 - 1)).isoformat()
    start = (day - timedelta(days=days - 1)).isoformat()
    rows, goal, marks, progress, due = _evidence(path, today, first)
    counts, passed, independent, assisted = Counter(), Counter(), Counter(), Counter()
    errors, missed, today_ac = Counter(), Counter(), set()
    prev = prev_ac = 0
    evidence = {}
    for pid, when, total, ac in rows:
        if pid not in PROBLEM_BY_ID:
            continue
        if when < start:
            prev += total
            prev_ac += ac
            continue
        name = PROBLEM_BY_ID[pid]["category"]
        counts[name] += total
        passed[name] += ac
        missed[pid] += total - ac
        if when == today and ac:
            today_ac.add(pid)
        evidence[pid, when] = {"problem_id": pid, "date": when, "submits": total, "ac_submits": ac}
    marked = set()
    for note in notes:
        pid = note["problem_id"]
        proof = evidence.get((pid, note["date"]))
        if not proof:
            continue
        choice = note["completion"]
        if choice in ("independent", "assisted") and proof["ac_submits"] and pid not in marked:
            marked.add(pid)
            bucket = independent if choice == "independent" else assisted
            bucket[PROBLEM_BY_ID[pid]["category"]] += 1
        if note["error"] in ERRORS and proof["ac_submits"] < proof["submits"]:
            errors[note["error"]] += 1
    examples = {}
    for pid, problem in PROBLEM_BY_ID.items():
        examples.setdefault(problem["category"], pid)
    topics = []
    for name, parents in PARENTS.items():
        if name not in examples:
            continue
        topics.append({"topic": name, "parents": tuple(p for p in parents if p in examples), "submits": counts[name],
                       "ac_submits": passed[name], "independent": independent[name], "assisted": assisted[name],
                       "example": _problem(examples[name])})
    topic = max(counts, key=lambda k: (counts[k] - passed[k], counts[k]), default="none")
    recommendation, plan = _plan(goal, minutes, today_ac, due, missed, marks, progress)
    profile = {
        "date": today, "days": days, "goal": goal, "minutes": minutes,
        "submits": sum(counts.values()), "ac_submits": sum(passed.values()),
        "previous_submits": prev, "previous_ac_submits": prev_ac,
        "independent": sum(independent.values()), "assisted": sum(assisted.values()),
        "due": len(due), "topic": topic, "topic_submits": counts[topic], "topic_ac_submits": passed[topic],
        "error": errors.most_common(1)[0][0] if errors else "none",
        "problem_id": recommendation["problem_id"], "reason": recommendation["reason"],
    }
    if not 0 <= goal <= 100000 or any(type(v) is int and not 0 <= v <= 100000000 for v in profile.values()):
        raise AIServiceError("learning_unavailable", "暂时无法核实学习记录，请稍后再试。")
    with closing(connect_auth()) as gate:
        _authorize(gate, owner_id, path, owner["revision"])
    return {"profile": profile, "revision": owner["revision"], "topics": topics, "today_rounds": len(today_ac),
            "recommendation": recommendation, "plan": plan, "errors": dict(errors), "notes": notes,
            "evidence": list(evidence.values()), "start": start, "previous_start": first}
