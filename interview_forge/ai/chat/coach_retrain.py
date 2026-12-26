"""Personal, opt-in practice cards. Only categorical outcomes enter the learning DB."""
from __future__ import annotations

import hmac
import secrets
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta

from interview_forge.ai.errors import AIServiceError
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import _session_digest, connect_auth
from interview_forge.services.learning_owner import checked_path, personal_db


@dataclass(frozen=True)
class Question:
    prompt: str
    options: tuple[str, str, str]
    answer: int
    hint: str
    explanation: str


# Keep the option order stable. Persisted first choices refer to these indices.
_QUESTIONS = {
    ("pool", 1): Question(
        "图片服务的 Java ThreadPoolExecutor 有 2 个核心线程，最多 4 个线程，队列能放 2 个任务。"
        "当前只有 2 个线程且都在忙，队列为空。依次提交 3 个任务，期间没有任务结束，线程均能正常创建。会怎样？",
        ("先新建两个线程，第三个任务入队", "前两个任务入队，第三个交给新建的线程", "前两个任务入队，第三个被拒绝"),
        1,
        "线程数达到核心数以后，想想线程池先检查队列还是先扩容。",
        "达到核心线程数后先尝试入队。前两个任务占满队列，第三个入队失败，此时还没到最大线程数，"
        "所以新建第 3 个线程执行它。",
    ),
    ("pool", 7): Question(
        "报表服务的 Java ThreadPoolExecutor 有 3 个核心线程，最多 12 个线程，使用无界队列。"
        "当前只有 3 个线程且都在忙，队列里已有 50 个任务。服务正常运行，内存充足。又提交一份报表，会怎样？",
        ("立即增加一个线程执行它", "已有积压，直接拒绝这份报表", "报表继续排队，最大线程数不会因为积压就生效"),
        2,
        "这次提交还能入队吗？队列长度是否直接触发扩容？",
        "3 个核心线程都忙时，新任务仍能进入无界队列。入队成功就不会因这次提交扩到第 4 个线程。"
        "只调高最大线程数无法解决这种排队。",
    ),
    ("delivery", 1): Question(
        "仓库按库存变动消息扣减库存。消息至少投递一次，同一笔变动的业务编号不变。"
        "消费者在库存事务提交后、确认消息前崩溃。怎样让重投不再扣一次，同时避免漏扣？",
        ("同一事务内按业务编号唯一登记，登记成功才扣库存，提交后再确认",
         "先确认消息，再提交库存事务", "扣库存提交后，在另一个事务里登记已处理"),
        0,
        "分别考虑程序在数据库提交前后崩溃，哪两次写入必须一起生效？",
        "业务编号的唯一登记和扣减在同一事务内提交，重投时已有登记便不会再扣。提前确认可能漏扣，"
        "分开提交则可能在扣减后、登记前崩溃。",
    ),
    ("delivery", 7): Question(
        "退款消息可能重投。支付方已受理退款，但回包丢失，本地只记了待处理。"
        "支付方支持按幂等键查询和重试，去重期限覆盖全部重试。怎样既补齐结果又避免重复退款？",
        ("本地订单号有唯一约束，每次调用支付方时生成新键",
         "超时就把退款标记为失败，不再查支付方",
         "为每笔退款固定一个幂等键，按键核对结果，必要时使用同一键重试"),
        2,
        "本地事务能否回滚已被支付方受理的操作？重试时支付方靠什么识别同一笔退款？",
        "超时不代表支付方没有执行。本地唯一约束只管本地写入。用同一退款键核对和重试，"
        "在支付方承诺的去重期限内才能避免重复副作用。",
    ),
    ("isolation", 1): Question(
        "PostgreSQL 中会话 A 以读已提交开启事务，普通 SELECT 查到余额 40。"
        "B 改为 25 但暂未提交，A 第二次普通查询。随后 B 提交，A 第三次普通查询。"
        "A 从未写入，也没有其他更改。后两次各读到多少？",
        ("40 和 25", "25 和 25", "40 和 40"),
        0,
        "比较每条查询开始时，哪些版本已经提交。",
        "第二次查询时 B 的 25 尚未提交，所以看到 40。第三次取得新快照时 B 已提交，看到 25。",
    ),
    ("isolation", 7): Question(
        "PostgreSQL 中 A 以可重复读 BEGIN，还没有运行过查询或修改。"
        "B 把座位数从 9 改为 7 并提交。A 第一次普通 SELECT 后，B 又改为 6 并提交。"
        "A 在同一事务中再次普通 SELECT。没有其他操作。两次查询的结果是？",
        ("9 和 9", "7 和 6", "7 和 7"),
        2,
        "BEGIN 与第一条非事务控制语句取得快照是在同一时刻吗？",
        "第一次查询建立事务快照时已能看到 7。下一条普通查询沿用该快照，不会看到随后提交的 6。",
    ),
    ("evidence", 1): Question(
        "你用链路日志定位了商品页的重复查询，同事实现缓存并上线。同期还扩了容，"
        "团队看板显示 P95 从 800 毫秒降到 500 毫秒。面试时哪种表述最有依据？",
        ("我负责缓存上线，使 P95 降低了 300 毫秒",
         "我用日志定位了重复查询，同事上线缓存。团队观察到 P95 下降，需控制扩容影响再判断缓存贡献",
         "我没有改缓存代码，因此无法说明自己做过什么"),
        1,
        "把你能展示的工作、团队完成的工作和指标变化分别列出来。",
        "日志能支持你负责定位，缓存实现属于同事。两项变化同时发生，团队看板不能单独证明缓存贡献了全部降幅。",
    ),
    ("evidence", 7): Question(
        "你写了质检脚本，同事调整了抽样规则。上线后团队的漏检率下降。"
        "若要验证自己写的脚本是否有贡献，下面哪项证据最有说服力？",
        ("提供自己的代码变更，在同一批独立标注的样本上固定抽样规则，对照新旧脚本的漏检率",
         "提供自己的提交次数，并引用团队上线后的漏检率",
         "用旧规则跑上月样本，用新规则跑本月样本，把差异都归给脚本"),
        0,
        "一份证据说明谁做了改动，另一份要排除样本与抽样规则变化。",
        "代码变更能说明个人职责。使用相同的标注样本和抽样规则，仅替换脚本，才能估计脚本在该批样本上的影响。"
        "这仍不能把线上全部变化归给个人。",
    ),
}


def _conflict():
    return AIServiceError("retrain_changed", "训练卡已变化或尚未到期，请刷新查看。", status=409)


def _validate(body: dict) -> None:
    op, topic = body.get("op"), body.get("topic")
    if not isinstance(topic, str) or (topic, 1) not in _QUESTIONS:
        raise ValueError("请选择已支持的训练主题。")
    keys = {"op", "topic", "scope"}
    if op == "save":
        if body.get("consent") is not True:
            raise AIServiceError("retrain_consent_required", "请先确认保存这张训练卡。", status=403)
        if body.get("source") not in ("lab", "chat", "voice"):
            raise ValueError("请选择训练来源。")
        keys.update(("consent", "source"))
        if "days" in body:
            keys.add("days")
    elif op == "reschedule":
        keys.add("days")
    elif op == "answer":
        keys.add("choice")
        if type(body.get("choice")) is not int:
            raise ValueError("请选择一个有效选项。")
    elif op not in ("drop", "hint"):
        raise ValueError("训练卡操作无效。")
    if set(body) != keys or not isinstance(body["scope"], str):
        raise ValueError("请只提交当前训练卡所需的参数。")
    if "days" in body and (type(body["days"]) is not int or not 1 <= body["days"] <= 7):
        raise ValueError("请设置 1 到 7 天后的练习。")


def _initialize(db):
    # Created only by the first consented save. The revision survives removal
    # of the last card so an old save cannot restore withdrawn consent.
    db.execute("""CREATE TABLE coach_retrain_revision (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision TEXT NOT NULL
    )""")
    _create_cards(db)


def _create_cards(db):
    db.execute("""CREATE TABLE coach_retrain_cards (
        topic TEXT PRIMARY KEY NOT NULL CHECK(topic IN ('pool','delivery','evidence','isolation')),
        source TEXT NOT NULL CHECK(source IN ('lab','chat','voice')),
        saved_on TEXT NOT NULL, due TEXT, hinted INTEGER NOT NULL DEFAULT 0 CHECK(hinted IN (0,1))
    )""")
    db.execute("""CREATE TABLE coach_retrain_answers (
        topic TEXT NOT NULL REFERENCES coach_retrain_cards(topic) ON DELETE CASCADE,
        day INTEGER NOT NULL CHECK(day IN (1,7)), answered_on TEXT NOT NULL,
        choice INTEGER NOT NULL CHECK(choice BETWEEN 0 AND 2),
        hinted INTEGER NOT NULL CHECK(hinted IN (0,1)), correct INTEGER NOT NULL CHECK(correct IN (0,1)),
        PRIMARY KEY(topic, day)
    )""")


def _allow_isolation(db):
    # The three-topic development schema is upgraded under the caller's
    # write transaction. A conflict rolls back both copies and the new save.
    schema = db.execute("SELECT sql FROM sqlite_master WHERE name='coach_retrain_cards'").fetchone()[0]
    if "('pool','delivery','evidence')" not in schema:
        return
    db.execute("ALTER TABLE coach_retrain_cards RENAME TO coach_retrain_prior_cards")
    db.execute("ALTER TABLE coach_retrain_answers RENAME TO coach_retrain_prior_answers")
    _create_cards(db)
    db.execute("INSERT INTO coach_retrain_cards SELECT * FROM coach_retrain_prior_cards")
    db.execute("INSERT INTO coach_retrain_answers SELECT * FROM coach_retrain_prior_answers")
    db.execute("DROP TABLE coach_retrain_prior_answers")
    db.execute("DROP TABLE coach_retrain_prior_cards")


def _revision(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='coach_retrain_revision'").fetchone():
        return None
    row = db.execute("SELECT revision FROM coach_retrain_revision WHERE singleton=1").fetchone()
    if row is None:
        raise _conflict()
    return row[0]


def _cards(db, today: date) -> list[dict]:
    cards = []
    for row in db.execute("SELECT * FROM coach_retrain_cards ORDER BY due IS NULL, due, topic"):
        topic = row["topic"]
        results = []
        for attempt in db.execute("SELECT * FROM coach_retrain_answers WHERE topic=? ORDER BY day", (topic,)):
            day = attempt["day"]
            results.append({"day": day, "date": attempt["answered_on"], "choice": attempt["choice"],
                            "hinted": bool(attempt["hinted"]), "correct": bool(attempt["correct"]),
                            "explanation": _QUESTIONS[topic, day].explanation})
        day = 7 if results else 1
        done = row["due"] is None
        ready = not done and row["due"] <= today.isoformat()
        card = {"topic": topic, "source": row["source"], "day": day, "due": row["due"],
                "ready": ready, "hinted": bool(row["hinted"]), "done": done, "results": results}
        if ready:
            question = _QUESTIONS[topic, day]
            card.update(question=question.prompt, options=list(question.options))
            if card["hinted"]:
                card["hint"] = question.hint
        cards.append(card)
    return cards


def _change(db, body: dict, today: date) -> None:
    topic, op = body["topic"], body["op"]
    row = db.execute("SELECT * FROM coach_retrain_cards WHERE topic=?", (topic,)).fetchone()
    if op == "save":
        if row is not None:
            raise _conflict()
        if topic == "isolation":
            _allow_isolation(db)
        due = today + timedelta(days=body.get("days", 1))
        db.execute("INSERT INTO coach_retrain_cards(topic,source,saved_on,due) VALUES(?,?,?,?)",
                   (topic, body["source"], today.isoformat(), due.isoformat()))
        return
    if row is None:
        raise _conflict()
    if op == "drop":
        db.execute("DELETE FROM coach_retrain_cards WHERE topic=?", (topic,))
        return
    if row["due"] is None:
        raise _conflict()

    # Stage follows the first recorded choice, never elapsed time alone.
    first = db.execute("SELECT answered_on FROM coach_retrain_answers WHERE topic=? AND day=1",
                       (topic,)).fetchone()
    day = 7 if first else 1
    seventh = date.fromisoformat(row["saved_on"]) + timedelta(days=7)
    if op == "reschedule":
        due = today + timedelta(days=body["days"])
        if first:
            due = max(due, seventh, date.fromisoformat(first[0]) + timedelta(days=1))
        db.execute("UPDATE coach_retrain_cards SET due=? WHERE topic=?", (due.isoformat(), topic))
        return
    if row["due"] > today.isoformat():
        raise _conflict()
    if op == "hint":
        db.execute("UPDATE coach_retrain_cards SET hinted=1 WHERE topic=?", (topic,))
        return

    choice = body["choice"]
    question = _QUESTIONS[topic, day]
    if not 0 <= choice < len(question.options):
        raise ValueError("请选择一个有效选项。")
    db.execute("""INSERT INTO coach_retrain_answers(topic,day,answered_on,choice,hinted,correct)
                  VALUES(?,?,?,?,?,?)""",
               (topic, day, today.isoformat(), choice, row["hinted"], int(choice == question.answer)))
    due = max(seventh, today + timedelta(days=1)).isoformat() if day == 1 else None
    db.execute("UPDATE coach_retrain_cards SET due=?,hinted=0 WHERE topic=?", (due, topic))


def manage(user, cookie: str, body: dict | None) -> dict:
    """Compare the browser snapshot and mutate in the same transaction."""
    owner, name = int(user["id"]), user["username"]
    key = cookie.encode()
    login = hmac.digest(key, f"retrain/login/{owner}".encode(), "sha256").hex()[:32]
    if body is None:
        # Only the authenticated read can enroll a new personal learning DB.
        personal_db(user)
    else:
        _validate(body)
        supplied = body["scope"]
        if not supplied.isascii() or not hmac.compare_digest(supplied[:32], login):
            raise AIServiceError("retrain_scope", "登录已变化，请重新打开训练卡。", status=403)

    # Follow the existing auth -> learning lock order. Revalidate the live
    # session under the auth gate even if the HTTP middleware cached a user.
    begin = "BEGIN" if body is None else "BEGIN IMMEDIATE"
    with closing(connect_auth()) as gate, gate:
        gate.execute(begin)
        path = checked_path(owner, name, gate=gate)
        with closing(server_runtime.connect(path)) as db, db:
            db.execute(begin)
            if not gate.execute("""SELECT 1 FROM sessions s JOIN users u ON u.id=s.user_id
                    WHERE s.token=? AND s.expires_at>? AND u.is_active=1 AND u.id=? AND u.username=?""",
                                (_session_digest(cookie), server_runtime.now_iso(), owner, name)).fetchone():
                raise AIServiceError("retrain_login", "请重新登录。", status=401)
            today = server_runtime.business_now().date()

            def scope(revision):
                stamp = f"retrain/snapshot/{owner}/{today}/{revision}".encode()
                return login + hmac.digest(key, stamp, "sha256").hex()[:32]

            revision = _revision(db)
            if body is not None:
                if not hmac.compare_digest(body["scope"], scope(revision)):
                    raise _conflict()
                if revision is None:
                    if body["op"] != "save":
                        raise _conflict()
                    _initialize(db)
                _change(db, body, today)
                revision = secrets.token_hex(16)
                db.execute("""INSERT INTO coach_retrain_revision VALUES(1, ?)
                              ON CONFLICT(singleton) DO UPDATE SET revision=excluded.revision""", (revision,))
            return {"scope": scope(revision), "cards": _cards(db, today) if revision is not None else []}
