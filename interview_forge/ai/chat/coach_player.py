"""Resolve a narrow playback command from the public catalog, never from generated text."""
from __future__ import annotations

import json
import re
import unicodedata
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from interview_forge.ai.chat import coach_access, coach_client, coach_teaching
from interview_forge.core.paths import ROOT
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import connect_auth
from interview_forge.services.learning_owner import checked_path


def _compact(text):
    return "".join(unicodedata.normalize("NFKC", text).split()).casefold().strip("。!?.,")


@lru_cache(maxsize=1)
def _titles():
    try:
        rows = json.loads((ROOT / "assets/coach-animations.json").read_text(encoding="utf-8"))
        return {int(pid): row[0] for pid, row in rows.items()
                if int(pid) in coach_teaching.animations() and isinstance(row[0], str)}
    except (OSError, ValueError, IndexError, TypeError, AttributeError, KeyError):
        return {}


_POLITE = r"(?:(?:请|麻烦|能否|可以|帮我|给我|我想看|我想让你|我想|来个){0,3})"
_PLAY = r"(?:(?:用|使用|通过)?(?:原题|本站)?动画(?:演示|展示|讲解)?|演示|播放|打开|展示)(?:一下|下)?"
_SUFFIX = r"(?:的?(?:原题)?动画(?:演示)?|怎么做的?|怎么解|的做法|的解法)?(?:吧|吗|好吗)?"
_COMMAND = re.compile(_POLITE + _PLAY + r"(?P<target>.+?)" + _SUFFIX)
_TRAILING = re.compile(_POLITE + r"(?P<target>.+?)(?:的?(?:原题)?动画(?:演示)?|[,，]?(?:使用|用)动画演示)")
_AGAIN = re.compile(_POLITE + r"(?:再)?(?:用|使用|通过|打开|播放|展示|来个)?(?:原题|本站)?动画(?:演示|展示|讲解|说明)?(?:一下|下|一遍)?(?:吧|好吗|可以吗)?")
_REPLAY = re.compile(_POLITE + r"再(?:演示|播放)(?:一下|下|一遍)(?:吧|好吗|可以吗)?")
_NUMBER = re.compile(r"(?:第|题号|lc|leetcode|力扣|#)?([1-9]\d{0,7})(?:道?题)?(.*)")


def _identify(label):
    titles = _titles()
    if number := _NUMBER.fullmatch(label):
        pid = int(number[1])
        if pid in titles and (not number[2] or _compact(titles[pid]) == number[2]):
            return pid
        return None
    matches = [pid for pid, name in titles.items() if _compact(name) == label]
    return matches[0] if len(matches) == 1 else None


def _direct(text):
    for pattern in (_COMMAND, _TRAILING):
        if match := pattern.fullmatch(text):
            if target := _identify(match["target"]):
                return target
    return None


def _last_player(path, sid):
    # A bare "再演示一下" is ambiguous. Replay only the immediately preceding
    # local card, with its own completed receipt, never a page or a model guess.
    with closing(server_runtime.connect(path)) as db:
        row = db.execute(
            """SELECT m.metadata_json, r.result_json, r.turn_id
               FROM chat_messages m JOIN chat_request_ledger r
                 ON r.session_id=m.session_id AND r.assistant_message_id=m.id
               WHERE m.session_id=? AND m.role='assistant' AND r.status='completed'
                 AND m.id=(SELECT max(id) FROM chat_messages WHERE session_id=m.session_id)
                 AND r.quota_state='exempt'""", (sid,),
        ).fetchone()
    if not row:
        return None
    try:
        meta = json.loads(row[0], object_pairs_hook=coach_client._unique_fields)
        done = json.loads(row[1], object_pairs_hook=coach_client._unique_fields)["done"]
        for item, key in ((meta, "stream_message_id"), (done, "message_id")):
            if item[key] != row[2] or item["usage"]["backend"] != "site_animation":
                return None
            view = coach_teaching.validated_interactive(item["interactive_view"])
            if not view or len(view["blocks"]) != 1 or view["blocks"][0]["type"] != "animation":
                return None
        if meta["interactive_view"] == done["interactive_view"]:
            return view["blocks"][0]["problem_id"]
    except (KeyError, TypeError, ValueError, RecursionError):
        return None
    return None


def _recent(path, sid, empty_page_target):
    # Only skip adjacent, receipted playback requests. Do not read replies,
    # search another session or fall back to an unrelated page after a miss.
    with closing(server_runtime.connect(path)) as db:
        rows = db.execute(
            """SELECT m.id,m.role,CASE WHEN m.role='user' THEN substr(m.content,1,321) END,
                      l.status,l.assistant_message_id
               FROM chat_messages m LEFT JOIN chat_request_ledger l
                 ON l.session_id=m.session_id AND l.user_message_id=m.id
               WHERE m.session_id=? ORDER BY m.id DESC LIMIT 8""", (sid,)
        ).fetchall()
    if not rows:
        return empty_page_target
    for answer, question in zip(rows[::2], rows[1::2]):
        raw = question[2]
        if (answer[1] != "assistant" or question[1] != "user" or question[3] != "completed"
                or question[4] != answer[0] or not raw or len(raw) > 320 or len(raw.splitlines()) != 1
                or coach_teaching.declines_visual(raw)):
            return None
        text = _compact(raw)
        if _REPLAY.fullmatch(text):
            return _last_player(path, sid)
        if _AGAIN.fullmatch(text):
            continue
        bare = re.fullmatch(_POLITE + r"(?:讲解|解释|说说|讲讲)?(?P<target>.+?)" + _SUFFIX, text)
        return _direct(text) or (_identify(bare["target"]) if bare else None)
    return None


def target(path, sid, message, page):
    if (len(message) > 320 or len(message.splitlines()) != 1 or coach_teaching.declines_visual(message)
            or page and (page.selected_text or page.chapter_excerpt)):
        return None
    text = _compact(message)
    switched = coach_teaching.switched_target(text)
    if switched != text:
        text = re.sub(r"[,。]?(?:请)?(?:放|播放|打开|演示)(?=原题动画$)", "", switched)
    if _REPLAY.fullmatch(text):
        return _last_player(path, sid)
    if _AGAIN.fullmatch(text):
        pid = page.problem_id if page and page.page_type == "problem" else None
        return _recent(path, sid, pid if pid in _titles() else None)
    return _direct(text)


def emit(service, path, owner, attempt, message, pid):
    sid = attempt.session_id
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE")
        row = gate.execute("SELECT username FROM users WHERE id=? AND is_active=1", (owner,)).fetchone()
        if not row or checked_path(owner, row[0], gate=gate).resolve() != path.resolve():
            raise coach_client.not_found()
        if coach_access.protected(path, sid, gate):
            coach_access.check_session(owner, sid, gate)
        view = {"v": 1, "blocks": [{"type": "animation", "problem_id": pid}]}
        if not coach_teaching.validated_interactive(view):
            raise coach_client.unavailable()
        name = _titles()[pid]
        text = f"第 {pid} 题《{name}》的本站动画。点「下一步」逐步看，点「问原题」把题号和题名填入草稿。本次播放不扣问答额度。"
        service._save_user_message(
            user_db=path, session_id=sid, content=message, attempt=attempt,
            naming=(f"{name} · 动画", False),
        )
        service._save_assistant_message(
            user_db=path, session_id=sid, content=text, stream_message_id=attempt.turn_id, attempt=attempt,
            usage={"backend": "site_animation", "input_tokens": 0, "output_tokens": 0},
            interactive_view=view,
        )
