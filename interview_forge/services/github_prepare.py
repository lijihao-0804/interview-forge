"""Pick a small, versioned project brief locally. No model call or code export."""
from __future__ import annotations

import ast
import re
import textwrap
import unicodedata
from dataclasses import replace
from urllib.parse import quote

from . import github_app as app
from . import github_history as history
from . import github_mcp, project_github as source

# Used in both directions. Only this vocabulary, never arbitrary identifiers,
# comments, paths, titles or string literals, can appear in an automatic draft.
_TOPICS = {
    "语音": "voice speech audio microphone mic sound",
    "音频": "audio sound pcm samples output worklet",
    "播放": "play playback audible output sound stream worklet",
    "续播": "resume resumed restart onset handoff continuation playback worklet",
    "缓存": "cache caches redis expiry expire ttl eviction",
    "过期": "expire expired expiry expiration ttl deadline",
    "订单": "order orders checkout cart",
    "支付": "payment payments pay billing",
    "幂等": "idempotent idempotency dedup deduplicate duplicate",
    "去重": "duplicate duplicates dedup deduplicate unique",
    "并发": "mutex locks lock concurrent concurrency semaphore worker pool",
    "队列": "queue queues enqueue dequeue backlog",
    "调度": "schedule scheduler scheduling jobs task tasks worker",
    "重试": "retry retries backoff attempts",
    "超时": "timeout deadline abort expired",
    "限流": "throttle limit limiter quota rate",
    "登录": "login signin oauth session authentication auth",
    "权限": "auth authorize permission permissions grant access",
    "会话": "session sessions conversation chat",
    "消息": "message messages event events notification",
    "数据": "database data db store sql storage",
    "搜索": "search retrieval index query",
    "检索": "retrieval search rank embedding vector",
    "上传": "upload uploads file files",
    "推荐": "recommend recommendation rank ranking",
    "路由": "router routing route routes",
    "接口": "api handler handlers endpoint controller",
    "同步": "sync synchronization reconcile",
    "事务": "transaction commit rollback atomic",
    "服务": "server service services",
    "状态": "state status transition",
    "计数": "count counter total",
    "校验": "check validate verify validation",
    "阈值": "threshold level cutoff",
    "重启": "restart reset",
    "缓冲": "buffer buffering",
    "时间": "time duration timestamp elapsed",
    "音量": "level amplitude volume rms",
    "采样": "sample samples sampleRate sampling",
    "可听输出": "audible onset",
    "恢复": "resume resumed restart recovery recover",
    "异常": "error exception fail failed",
    "解析": "parse parser parsing",
    "渲染": "render renderer view",
}
_WORDS = {k: set(v.split()) for k, v in _TOPICS.items()}
_NAME = r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}"
_NAMES = re.compile(rf"{_NAME}(?:/{_NAME})?")
_IGNORE = {"github", "git", "pr", "ai", "app", "readme", "repo", "code"}
_REJECT = re.compile(r"不要|别读|不许|禁止|不想|不需要|无需|不必|别看|取消|算了|举例|例如|假如|假设|怎么授权|如何授权|://|[<>\"“”「」\x00-\x1f]")


def reserved_request(text):
    """A stale composer must not pass an explicit repository command to chat."""
    text = unicodedata.normalize("NFKC", text).strip()
    if re.match(r"@(?:项目|github)\s+", text, re.I):
        return True
    if not re.search(r"[a-z0-9_][a-z0-9_.-]+", text, re.I):
        return False
    if re.search(r"不要|别读|不许|禁止|不想|不需要|无需|不必|别看|取消|算了|举例|例如|假如|假设|是什么意思|"
                 r"(?:如何|怎么|怎样)(?:去|才能|让.{0,8})?(?:读取?|查看|授权)|[“”「」\"]", text):
        return False
    target = re.search(r"github|仓库|项目|[a-z0-9_.-]+/[a-z0-9_.-]+", text, re.I)
    read = re.search(r"读取|读一[下读]|打开|看一下|查看|查阅|扫描|分析一下", text)
    interview = re.search(r"深挖|面试我|问我|追问|项目面试|模拟面试|考我|准备面试", text)
    # Keep the repository panel's own example out of normal chat as well.
    # A standalone question about verification is not repository consent.
    directive = re.match(r"^(?:请帮我|请你|请|帮我|麻烦你)?(?:先|优先|重点)?核验\s*(?:我的)?"
                         r"(?:(?:github\s*)?(?:仓库|项目)\s*[a-z0-9_]|"
                         r"[a-z0-9_.-]+\s*(?:项目|仓库|/[a-z0-9_]))", text, re.IGNORECASE)
    review = read and re.search(r"(?:重点|优先|主要|着重|先)(?:问(?!题)|考(?!虑)|核验)", text)
    by_name = re.search(r"(?:用|围绕|根据|从|基于|拿|读|看下|查看|读取|分析).{0,24}[a-z0-9_]", text, re.I)
    direct = re.fullmatch(r"(?:请|帮我|请帮我|麻烦你)?(?:读一下|读取|读一读|打开)(?:一下)?\s*[a-z0-9_.-]+", text, re.I)
    return bool(direct or directive or target and (read or interview) or (interview or review) and by_name)


def _terms(text):
    return set(re.findall("[a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).lower()))


def _key(name):
    return re.sub(r"[._-]", "", name.casefold())


def _target(allowed, text):
    names = [s.strip(".") for s in _NAMES.findall(text)]
    explicit = [s.lower() for s in names if "/" in s]
    if explicit:
        if len(explicit) != 1 or explicit[0] not in allowed:
            return None
        return allowed[explicit[0]]
    # Never silently substitute a popularity pick or a public fallback.
    matches = [r for r in allowed.values() if any(
        _key(r.name.split("/")[1]) == _key(n) for n in names if _key(n) and n.lower() != "github"
    )]
    return matches[0] if len(matches) == 1 else None


def _line(text):
    # Discard comment lines and quoted strings before detecting operations.
    if text.lstrip().startswith(("//", "*", "#", "/*", "<!--")):
        return ""
    return re.sub(r"""(['"\x60]).*?\1""", "", text[:450]).split("//", 1)[0].split("#", 1)[0]


def _signals(row):
    words = _terms(row)
    return [k for k, v in _WORDS.items() if words & v]


def _focus(text, repo):
    words = _terms(text) - _terms(repo.name) - _IGNORE
    for label, tokens in _WORDS.items():
        if label in text:
            words.update(tokens)
    return words


def _rank(files, words):
    def score(item):
        path = item.path.rsplit(".", 1)[0]
        leaf = path.rsplit("/", 1)[-1]
        matches = len(words & _terms(leaf)) * 4 + len(words & _terms(path))
        if not words:
            matches = int(bool(_terms(leaf) & {"app", "server", "main", "index", "api", "service"}))
        return matches
    candidates = sorted(((score(f), f) for f in files if f.kind in ("code", "test")),
                        key=lambda pair: (-pair[0], pair[1].kind != "code", pair[1].path))
    # Avoid weak filename matches when the more specific module is present.
    # A test must match the selected implementation stem.
    best = max((n for n, f in candidates if f.kind == "code"), default=0)
    code = [f for n, f in candidates if n and n * 2 > best and f.kind == "code"][:2]
    stems = {f.path.rsplit("/", 1)[-1].split(".")[0].lower() for f in code}
    tests = [f for n, f in candidates if n and f.kind == "test" and
             re.sub(r"^test_|_test$|tests?$", "", f.path.rsplit("/", 1)[-1].split(".")[0].lower()) in stems]
    return (code + tests[:1])[:source.MAX_SELECTED]


_COMPARISON = re.compile(
    r"(>=|<=|===|==|!=|(?<![=])>|<)\s*"
    r"((?:\d{1,4}(?:\.\d{1,4})?|\.\d{1,4})(?:/[1-9]\d{0,4})?)(?=\s*(?:$|[;:),&|]))"
)
_OP = {">=": "大于等于", "<=": "小于等于", ">": "大于", "<": "小于", "==": "等于",
       "===": "严格等于", "!=": "不等于"}


def _quantity(expression):
    terms = _terms(expression)
    if "-" in expression and "时间" in _signals(expression):
        return "时间差"
    if terms & {"count", "attempts", "size", "length"}:
        # Counter suffixes describe units. They do not establish what is
        # counted (e.g. upload_attempts need not mean retries).
        names = terms - {"count", "attempts", "size", "length"}
        entity = next((k for k, v in _WORDS.items() if names & v), "")
        suffix = "次数" if "attempts" in terms else "长度" if "length" in terms else "数量"
        return entity + suffix
    return "、".join(_signals(expression)[:2])


def _compared_quantity(line, match):
    # A predicate's assigned name and earlier clauses are not the operand.
    # Never label a comparison with words borrowed from either of them.
    left = re.split(r"&&|\|\||\b(?:and|or)\b|;|(?<![=!<>])=(?!=|>)", line[:match.start()])[-1]
    label = _quantity(left)
    # Shared keywords can name several topics. Don't imply which value was compared.
    return "数值" if not label or "、" in label else label


def _decision(lines):
    # Extract a directly observable branch effect, not a claim about the
    # entire program. Unsupported syntax stays as a hint. No code execution.
    try:
        tree = ast.parse(textwrap.dedent("\n".join(lines)))
    except (SyntaxError, ValueError, RecursionError):
        return ""
    for node in ast.walk(tree):
        if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
            continue
        test = node.test
        if len(test.ops) != 1 or not isinstance(test.left, (ast.Name, ast.Attribute)):
            continue
        op = {ast.Gt: "大于", ast.GtE: "大于等于", ast.Lt: "小于", ast.LtE: "小于等于",
              ast.Eq: "等于", ast.NotEq: "不等于"}.get(type(test.ops[0]))
        right = test.comparators[0]
        if (not op or not isinstance(right, ast.Constant) or type(right.value) not in (int, float)
                or not re.fullmatch(r"\d{1,4}(?:\.\d{1,4})?", str(right.value))):
            continue
        label = _quantity(test.left.id if isinstance(test.left, ast.Name) else test.left.attr)
        branch = node.body[0]
        action = {ast.Raise:"抛出异常", ast.Break:"退出循环", ast.Continue:"跳过本次循环",
                  ast.Delete:"执行删除"}.get(type(branch))
        if isinstance(branch, ast.Return) and isinstance(branch.value, ast.Constant):
            if type(branch.value.value) is bool:
                action = "返回真" if branch.value.value else "返回假"
            elif branch.value.value is None:
                action = "返回空值"
        if label and action:
            return f"该分支在{label}{op}{right.value}时{action}。"
    return ""


def _describe(lines, words, *, test=False):
    labels, checks = [], []
    ranked = sorted((s for s in lines if s.strip()), key=lambda s: -len(_terms(s) & words))
    for line in ranked:
        for label in _signals(line):
            if label not in labels:
                labels.append(label)
        for match in _COMPARISON.finditer(line):
            if len(checks) >= 2:
                break
            number = match[2]
            what = _compared_quantity(line, match)
            check = what + _OP[match[1]] + ("0" if number.startswith(".") else "") + number
            if check not in checks:
                checks.append(check)
    clues = "、".join(sorted(labels, key=lambda k: not bool(_WORDS[k] & words))[:4])
    parts = ["涉及" + clues] if clues else []
    if checks:
        parts.append("可见数值判断（" + "、".join(checks) + "）")
    if any(re.search(r"\b(?:del|delete|remove|evict|pop)\b", s) for s in ranked):
        parts.append("含移除操作")
    if any(re.search(r"\b(?:emit|postMessage|notify|publish|dispatchEvent)\b", s) for s in ranked):
        parts.append("含事件通知")
    if any(re.search(r"\b(?:assert|expect|assertEquals|assertEqual)\b", s) for s in ranked):
        parts.append("含断言")
    if any(re.search(r"\b(?:if|elif|case|switch|unless)\b", s) for s in ranked):
        parts.append("包含条件分支")
    if any(re.search(r"\b(?:throw|raise|except|catch)\b", s) for s in ranked):
        parts.append("有异常处理")
    if any(re.search(r"\b(?:await|async)\b", s) for s in ranked):
        parts.append("包含异步操作")
    if not clues and not checks and len(parts) < 2:
        return ""
    return "，".join(parts) + ("。仅为测试线索，未运行。" if test else "。")


def _best_span(lines, words):
    """A class declaration can match more keywords than its implementation.

    Compare the distinct matching terms on nearby executable lines. Prefer
    local decisions over declarations and repeated boilerplate. Never expand
    outside the normal excerpt budget.
    """
    hits = [(_terms(line) & words) if line.strip() else set() for line in lines]
    def rank(i):
        lo, hi = max(0, i - 5), i + 6
        context = hits[lo:hi]
        return (len(set().union(*context)), sum(bool(h) for h in context),
                bool(_COMPARISON.search(lines[i])), len(hits[i]), -i)

    best = max((i for i, h in enumerate(hits) if h), key=rank, default=0)
    start = max(0, best - 11)
    # Prefer a nearby definition so the excerpt includes what is being
    # evaluated and avoids accidentally attaching a preceding feature.
    for i in range(best, max(-1, best - 20), -1):
        if re.match(r"^\s*(?:(?:export|async|public|private)\s+)*(?:class|function|def|func|fn)\s+\w", lines[i]):
            start = i
            break
    return start + 1, best


def _fragment(get, entry, words):
    try:
        text = source._text(get, entry)
        lines = text.removesuffix("\n").split("\n")
    except source.BlockedFile:
        return None
    clean = [_line(s) for s in lines]
    start, idx = _best_span(clean, words)
    try:
        item = source._excerpt(entry, text, start, min(start + 33, len(lines)))
    except ValueError:
        try:
            item = source._excerpt(entry, text, idx + 1, None)
        except ValueError:
            return None
    chosen = clean[item["start"] - 1:item["end"]]
    if not any(chosen):
        return None
    decision = _decision(item["text"].splitlines()) if entry.path.endswith(".py") and entry.kind == "code" else ""
    item["suggestion"] = decision or _describe(chosen, words, test=entry.kind == "test")
    return item if item["suggestion"] else None


def _delta(patches, excerpts, words):
    """Describe a bound change only when both sides are otherwise identical."""
    active, removed, added = None, [], []
    for raw in patches.splitlines():
        if raw in excerpts:
            active, removed = raw, []
        elif raw.startswith("@@"):
            removed = []
        elif not raw.startswith(("+", "-")):
            active, removed = None, []
        elif active and raw.startswith("-"):
            removed.append(raw[1:].strip())
        elif active and raw[1:] in excerpts[active]:
            line = raw[1:].strip()
            added.append(_line(line))
            match = _COMPARISON.search(line)
            if (not match or len(removed) != 1 or _line(line) != line
                    or len(_COMPARISON.findall(line)) != 1):
                continue
            previous = _COMPARISON.search(removed[0])
            if not previous or _COMPARISON.sub("?", removed[0]) != _COMPARISON.sub("?", line):
                continue
            old, new = (_OP[m[1]] + m[2] for m in (previous, match))
            if old != new:
                what = _compared_quantity(line, match)
                return "片段中" + what + "的判断条件从“" + old + "”改成“" + new + "”。"
    return _describe(added, words)


def _related(get, repo, sha, selected, words, pin):
    # Filter by a pinned path, then prove overlap using the actual changed
    # lines. Do not trust titles, branch names or GitHub search snippets.
    path = quote(selected[0]["path"], safe="")
    excerpts = {s["path"]: set(s["text"].splitlines()) for s in selected}
    def details(patches):
        return _delta(patches, excerpts, words)

    rows = get(f"/commits?sha={sha}&path={path}&per_page=2", history._MAX_BODY, array=True)
    if not isinstance(rows, list) or len(rows) > 2:
        raise ValueError
    for row in rows:
        change = history._entry(row, repo, sha, "commit")
        item, _ = history._inspect(change, get, excerpts, explain=details)
        if not item["matched_paths"]:
            continue
        item["suggestion"] = "存在与所选片段相同的新增行。" + item["suggestion"] + "未验证上线效果。"
        selected.append(item)
        pin = replace(pin, commit=change.number)
        if repo.pulls:
            pulls = get(f"/commits/{change.number}/pulls?per_page=1", history._MAX_BODY, array=True)
            if not isinstance(pulls, list) or len(pulls) > 1:
                raise ValueError
            if pulls:
                pr = history._entry(pulls[0], repo, sha, "pull")
                evidence, stamp = history._inspect(pr, get, excerpts, explain=details)
                if evidence["matched_paths"]:
                    evidence["suggestion"] = (evidence["status"] + "。提交审查的新增行与所选片段有重合。"
                                              + evidence["suggestion"])
                    selected.append(evidence)
                    pin = replace(pin, number=stamp.number, stamp=stamp.stamp)
        break
    return pin


def prepare(scope, request):
    if not isinstance(request, str) or not 1 <= len(request) <= 240:
        raise ValueError
    text = unicodedata.normalize("NFKC", request).strip()
    if (not text or _REJECT.search(text) or source._sensitive(text)
            or any(unicodedata.category(c).startswith("C") for c in text)):
        return {"clarify": "request"}, None, None
    with app._api(scope) as api:
        target = _target(app._allowed(api), text)
        if not target:
            return {"clarify": "name"}, None, None
        repo, sha, tree, get = app._resolve(api, target.name)
        if history._evidence_scope(target) != history._evidence_scope(repo):
            raise ValueError
        words = _focus(text, repo)
        truncated, files = source._tree(get, tree, rank_paths=True)
        selected = []
        for entry in _rank(files, words):
            item = _fragment(get, entry, words)
            if item:
                selected.append(item)
        pin = None
        if selected and github_mcp.enabled() and api.left >= 14:
            pin = history.Pin(history._evidence_scope(repo), grant=api.session.grant)
            pin = _related(get, repo, sha, selected, words, pin)
        final, revision, head, _ = app._resolve(api, target.name)
        if (history._evidence_scope(final) != history._evidence_scope(repo)
                or (sha, tree) != (revision, head)):
            raise ValueError
        if not selected:
            return {"clarify": "direction"}, None, None
        result = {"repo": repo.name, "sha": sha, "sources": selected, "truncated": truncated}
        return result, pin, app.revision_digest(repo, sha, tree)
