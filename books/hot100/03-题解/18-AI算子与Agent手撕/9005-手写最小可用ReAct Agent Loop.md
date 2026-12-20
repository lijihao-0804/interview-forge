# 9005. 手写最小可用ReAct Agent Loop

[← AI算子与Agent手撕专题](../../02-专题/18-AI算子与Agent手撕.md) · [总目录](../../../../README.md) · [复习清单](../../00-总览/03-复习清单.md)

<div class="meta-badges problem-meta-common" aria-label="公共题目信息"><span class="mb diff-中等"><span class="mb-k">难度</span><b>中等</b></span></div>

<div class="meta-badges problem-meta legacy-problem-meta" data-hide-in-language="python" aria-label="Java 及同源语言解题信息"><span class="mb"><span class="mb-k">Java 主方法</span><b>消息历史状态循环 + 工具异常回灌 + 熔断</b></span><span class="mb"><span class="mb-k">时间</span><b>O(max_steps)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(max_steps)</b></span></div>

<div class="meta-badges problem-meta" data-lang-scope="true" data-lang="python" aria-label="Python 解题信息"><span class="mb"><span class="mb-k">Python 主方法</span><b>消息历史状态循环 + 工具异常回灌 + 熔断</b></span><span class="mb"><span class="mb-k">时间</span><b>O(max_steps)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(max_steps)</b></span></div>


## 题目与约束

面试常考“不用 LangChain/LangGraph，现场手写一个最小可用 Agent Loop”。请实现 `runAgentLoop`：
- 维护 `messages` 历史；
- 每轮调用模型得到回复，若无 `tool_calls` 直接返回最终答案；
- 若有 `tool_calls`，逐个派发执行：未知工具或抛异常时**不崩溃**，而是把错误提示作为观察结果回填给模型以便自我纠错；
- 内置 `max_steps` 步数上限与 `max_errors` 连续失败熔断，并截断过长工具输出防上下文溢出。

<section class="legacy-solution-panel java-solution-panel" data-hide-in-language="python" data-legacy-scope="true" markdown="1">

## Java 完整推导



### Java 核心不变量



> 每轮循环严格满足：调模型 → 无工具调用则收敛返回 → 有工具调用则校验执行并把结果/报错回填消息历史，受最大步数与连续失败熔断保护。

## 完整推导

### 思路推导

1. **清晰的状态退出条件**：① 模型不再请求工具（正常收敛）；② 达到 `max_steps`（防死循环）；③ 连续工具报错达 `max_errors`（防无进展循环）。
2. **Error Feedback 自纠错**：工具参数非法或执行异常时，捕获异常并将结构化错误文本回灌进 `role=tool` 消息，让下一轮模型修正参数或换策略。
3. **上下文预算防线**：单次工具返回做长度截断（生产中配合外部存储 + 引用 ID 卸载）。

### Java 实现

```java
class AgentLoop {
    interface LlmClient {
        Map<String, Object> chat(List<Map<String, String>> messages);
    }
    interface Tool {
        String run(String args) throws Exception;
    }

    public String run(String query, LlmClient llm, Map<String, Tool> tools, int maxSteps, int maxErrors) {
        List<Map<String, String>> messages = new ArrayList<>();
        messages.add(Map.of("role", "user", "content", query));
        int consecutiveErrors = 0;

        for (int step = 0; step < maxSteps; step++) {
            Map<String, Object> resp = llm.chat(messages);
            String toolName = (String) resp.get("tool_name");
            if (toolName == null || toolName.isEmpty()) {
                return (String) resp.getOrDefault("content", "");
            }
            String toolArgs = (String) resp.getOrDefault("tool_args", "");
            String obs;
            if (!tools.containsKey(toolName)) {
                obs = "ERROR: unknown tool " + toolName;
                consecutiveErrors++;
            } else {
                try {
                    String raw = tools.get(toolName).run(toolArgs);
                    obs = raw.length() > 4000 ? raw.substring(0, 4000) : raw;
                    consecutiveErrors = 0;
                } catch (Exception e) {
                    obs = "ERROR: " + e.getMessage();
                    consecutiveErrors++;
                }
            }
            messages.add(Map.of("role", "tool", "content", obs));
            if (consecutiveErrors >= maxErrors) {
                return "ABORTED: consecutive tool failures";
            }
        }
        return "ABORTED: max steps exceeded";
    }
}
```

### 复杂度

时间复杂度 `O(max_steps)`，空间复杂度 `O(max_steps)`。核心不变量：每轮循环严格满足：调模型 → 无工具调用则收敛返回 → 有工具调用则校验执行并把结果/报错回填消息历史，受最大步数与连续失败熔断保护。

### 易错点与扩展

- 工具执行报错时若直接 `raise` 中断整个循环，模型将失去根据报错修正参数的机会。
- 工具成功执行后必须把 `consecutive_errors` 重置为 0，仅对连续失败触发熔断。

</section>

<section class="language-panel" data-lang-scope="true" data-lang="python" markdown="1">

## Python 完整推导

### 核心思路

1. **清晰的状态退出条件**：① 模型不再请求工具（正常收敛）；② 达到 `max_steps`（防死循环）；③ 连续工具报错达 `max_errors`（防无进展循环）。
2. **Error Feedback 自纠错**：工具参数非法或执行异常时，捕获异常并将结构化错误文本回灌进 `role=tool` 消息，让下一轮模型修正参数或换策略。
3. **上下文预算防线**：单次工具返回做长度截断（生产中配合外部存储 + 引用 ID 卸载）。

### Python 实现

> 参考来源：2026 Agent 真实面经高频手撕补全（Hot100 扩展）
>
> 基于 2026 真实面经高频手撕统计补充的 Java + Python 双语教学实现。

```python
from typing import Any, Callable, Dict, List


class Solution:
    def runAgentLoop(
        self,
        query: str,
        llm_call: Callable[[List[Dict[str, str]]], Dict[str, Any]],
        tools: Dict[str, Callable[[str], str]],
        max_steps: int = 6,
        max_errors: int = 3,
    ) -> str:
        messages = [{"role": "user", "content": query}]
        consecutive_errors = 0

        for _ in range(max_steps):
            resp = llm_call(messages)
            tool_name = resp.get("tool_name")
            if not tool_name:
                return str(resp.get("content", ""))
            tool_args = str(resp.get("tool_args", ""))
            if tool_name not in tools:
                obs = f"ERROR: unknown tool {tool_name}"
                consecutive_errors += 1
            else:
                try:
                    obs = str(tools[tool_name](tool_args))[:4000]
                    consecutive_errors = 0
                except Exception as exc:
                    obs = f"ERROR: {type(exc).__name__}: {exc}"
                    consecutive_errors += 1
            messages.append({"role": "tool", "content": obs})
            if consecutive_errors >= max_errors:
                return "ABORTED: consecutive tool failures"
        return "ABORTED: max steps exceeded"
```

本题围绕「消息历史状态循环 + 工具异常回灌 + 熔断」展开，核心不变量为：每轮循环严格满足：调模型 → 无工具调用则收敛返回 → 有工具调用则校验执行并把结果/报错回填消息历史，受最大步数与连续失败熔断保护。写出主循环后务必核对边界与异常输入。

### 复杂度

- 时间复杂度：`O(max_steps)`。
- 空间复杂度：`O(max_steps)`。

时间复杂度 O(max_steps)，空间复杂度 O(max_steps)；核心围绕「消息历史状态循环 + 工具异常回灌 + 熔断」避免冗余扫描。

</section>

<!--bottom-nav-->
<div class="problem-nav">
<a class="problem-nav-btn" href="../18-AI算子与Agent手撕/9004-手写余弦相似度与RRF混合检索融合.html" target="_blank" rel="noopener noreferrer">← 上一题</a>
<a class="problem-nav-btn" href="../../../../index.html">🏠 回到 Hot 100 目录</a>
<a class="problem-nav-btn primary" href="../19-并发与工程手撕/9006-带TTL过期的线程安全LRU缓存.html" target="_blank" rel="noopener noreferrer">下一题 →</a>
</div>
<!--/bottom-nav-->
