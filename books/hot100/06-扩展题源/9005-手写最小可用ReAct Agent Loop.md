### 题目与约束

面试常考“不用 LangChain/LangGraph，现场手写一个最小可用 Agent Loop”。请实现 `runAgentLoop`：
- 维护 `messages` 历史；
- 每轮调用模型得到回复，若无 `tool_calls` 直接返回最终答案；
- 若有 `tool_calls`，逐个派发执行：未知工具或抛异常时**不崩溃**，而是把错误提示作为观察结果回填给模型以便自我纠错；
- 内置 `max_steps` 步数上限与 `max_errors` 连续失败熔断，并截断过长工具输出防上下文溢出。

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
