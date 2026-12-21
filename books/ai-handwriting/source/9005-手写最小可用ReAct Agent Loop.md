<!-- {"difficulty": "中等", "method": "消息历史状态循环 + 工具异常回灌 + 熔断", "time": "O(S+C)", "space": "O(S+C)", "invariant": "每轮循环严格满足：调模型 → 无工具调用则收敛返回 → 有工具调用则校验执行并把结果/报错回填消息历史，受最大步数与连续失败熔断保护", "track": "dev", "priority": "P0", "category": "智能体工程", "legacy": "18-AI算子与Agent手撕"} -->

### 题目与约束

实现一个最小 ReAct 循环，让模型根据工具结果继续作答。

- **输入**　用户问题、只读访问历史的模型回调、工具名到函数的映射，以及正整数 `max_steps` 和 `max_errors`。模型回复含文本 `content` 和调用列表 `tool_calls`（Java 用 `calls`）。每项含唯一 `id`、工具名 `name` 和字符串参数 `args`。
- **输出**　调用列表为空时返回回复文本。连续工具失败达到上限返回 `ABORTED: consecutive tool failures`。耗尽模型轮数仍无答案返回 `ABORTED: max steps exceeded`。
- **约束**　模型返回合法结构，工具接收并返回字符串。按列表顺序执行，每次成功只保留前 4000 个 Unicode 码点，并清零连续失败数。未知工具和普通执行异常各计一次失败，达到阈值立即终止。
- **样例**　问题为 `把 hi 转成大写`，上限分别为 `2,2`。第一轮依次请求不存在的工具和 `upper("hi")`，观察依次为 `ERROR: unknown tool` 和 `HI`。第二轮模型回复 `HI` 且无调用，返回 `HI`。

### 思路推导

先写用户消息。每轮只调用一次模型，有调用时先保存完整的助手请求，再给每个结果附上对应的调用 ID。即使同一工具出现两次，模型也能分清每条观察对应的参数。

失败计数跨轮保留，成功才重置。工具自己负责校验参数，普通异常只回填固定错误，避免暴露异常中的敏感信息。Java 使用 17 及以上版本，中断向上传播。截断单次结果不能保证整个历史满足模型的上下文预算。

### 复杂度与边界

设 `S` 为模型调用次数，`C` 为工具请求总数。忽略外部调用、按消息内容长度有界计，调度时间和历史空间均为 `O(S+C)`。若消息不限长，还需计入实际文本存储。

### Java 实现

```java
import java.util.*;

class AgentLoop {
    record Call(String id, String name, String args) {}
    record Reply(String content, List<Call> calls) {}
    record Message(String role, String content, List<Call> calls, String callId) {}
    interface LlmClient { Reply chat(List<Message> history); }
    interface Tool { String run(String args) throws Exception; }

    public String run(String query, LlmClient llm, Map<String, Tool> tools,
                      int maxSteps, int maxErrors) throws InterruptedException {
        List<Message> history = new ArrayList<>();
        history.add(new Message("user", query, List.of(), ""));
        int errors = 0;
        for (int step = 0; step < maxSteps; step++) {
            Reply r = llm.chat(history);
            if (r.calls().isEmpty()) return r.content();
            history.add(new Message("assistant", r.content(), r.calls(), ""));
            for (Call c : r.calls()) {
                Tool tool = tools.get(c.name());
                String obs;
                if (tool == null) {
                    obs = "ERROR: unknown tool";
                    errors++;
                } else {
                    try {
                        String raw = tool.run(c.args());
                        int end = raw.codePoints().limit(4000).map(Character::charCount).sum();
                        obs = raw.substring(0, end);
                        errors = 0;
                    } catch (InterruptedException e) {
                        throw e;
                    } catch (Exception e) {
                        obs = "ERROR: tool failed";
                        errors++;
                    }
                }
                history.add(new Message("tool", obs, List.of(), c.id()));
                if (errors >= maxErrors) return "ABORTED: consecutive tool failures";
            }
        }
        return "ABORTED: max steps exceeded";
    }
}
```

### Python 实现

```python
from typing import Any, Callable, Dict, List


class Solution:
    def runAgentLoop(
        self,
        query: str,
        llm_call: Callable[[List[Dict[str, Any]]], Dict[str, Any]],
        tools: Dict[str, Callable[[str], str]],
        max_steps: int = 6,
        max_errors: int = 3,
    ) -> str:
        messages = [{"role": "user", "content": query}]
        consecutive_errors = 0

        for _ in range(max_steps):
            resp = llm_call(messages)
            calls = resp.get("tool_calls", [])
            if not calls:
                return resp.get("content", "")
            messages.append({"role": "assistant", "content": resp.get("content", ""),
                             "tool_calls": calls})
            for call in calls:
                tool = tools.get(call["name"])
                if tool is None:
                    obs = "ERROR: unknown tool"
                    consecutive_errors += 1
                else:
                    try:
                        obs = tool(call["args"])[:4000]
                        consecutive_errors = 0
                    except Exception:
                        obs = "ERROR: tool failed"
                        consecutive_errors += 1
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": obs})
                if consecutive_errors >= max_errors:
                    return "ABORTED: consecutive tool failures"
        return "ABORTED: max steps exceeded"


def model(history):
    if len(history) == 1:
        return {"tool_calls": [{"id": "1", "name": "missing", "args": ""},
                               {"id": "2", "name": "upper", "args": "hi"}]}
    assert history[1]["role"] == "assistant"
    assert [m["tool_call_id"] for m in history[2:]] == ["1", "2"]
    assert history[2]["content"] == "ERROR: unknown tool"
    return {"content": history[-1]["content"]}


run = Solution().runAgentLoop
assert run("把 hi 转成大写", model, {"upper": str.upper}, 2, 2) == "HI"
assert run("q", model, {}, 2, 2) == "ABORTED: consecutive tool failures"
assert run("q", model, {}, 1, 3) == "ABORTED: max steps exceeded"
```
