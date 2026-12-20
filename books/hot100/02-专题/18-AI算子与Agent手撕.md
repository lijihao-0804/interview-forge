# AI算子与Agent手撕

[总目录](../../../README.md) · [算法模式地图](../00-总览/02-算法模式地图.md)

<section class="language-panel java-topic-panel" data-lang-scope="true" data-lang="java" markdown="1">

## Java 模式：AI算子与Agent手撕

### 识别信号

大模型注意力、归一化、检索融合或 Agent 工具循环手写。

聚焦 2026 Agent 岗最高频的 AI 算子与运行时手写：先写清张量维度或循环退出契约，再落代码。

### Java 核心不变量

> 先写清张量维度或状态转移契约，再保证数值稳定与循环退出条件。

### 下笔顺序

1. 先口述输入输出维度与不变量
2. 保证数值稳定（减 max / 加 eps / 除 sqrt(d_k)）
3. Agent Loop 必须写清退出条件与异常回灌熔断

### 工具箱

Softmax、RMSNorm、MHA、KV Cache、RRF、ReAct Loop。完整模板见 [Hot 100 算法模板](../04-模板/01-Hot100算法模板.md)。

### Java 练习顺序

| 顺序 | 题目 | 难度 | 主方法 | 时间 / 空间 |
|---:|---|---|---|---|
| 1 | [9001. 手写数值稳定Softmax与RMSNorm](../03-题解/18-AI算子与Agent手撕/9001-手写数值稳定Softmax与RMSNorm.md) | 简单 | 减最大值防溢出 + 均方根归一化 | O(n) / O(n) |
| 2 | [9002. 手写Multi-Head Attention(MHA)](../03-题解/18-AI算子与Agent手撕/9002-手写Multi-Head Attention%28MHA%29.md) | 中等 | QKV投影 + 多头拆分 + 缩放点积注意力 | O(L²·D) / O(H·L²) |
| 3 | [9003. 手写带KV Cache的增量注意力](../03-题解/18-AI算子与Agent手撕/9003-手写带KV Cache的增量注意力.md) | 中等 | Decode 步增量拼接历史 K/V | O(L·D) / step / O(L·D) |
| 4 | [9004. 手写余弦相似度与RRF混合检索融合](../03-题解/18-AI算子与Agent手撕/9004-手写余弦相似度与RRF混合检索融合.md) | 简单 | 向量点积归一化 + 倒数排名融合 | O(M·K log K) / O(N) |
| 5 | [9005. 手写最小可用ReAct Agent Loop](../03-题解/18-AI算子与Agent手撕/9005-手写最小可用ReAct Agent Loop.md) | 中等 | 消息历史状态循环 + 工具异常回灌 + 熔断 | O(max_steps) / O(max_steps) |

### 复习标准

- 能在 30 秒内说出每题的核心不变量。
- 能不看答案写出主循环或递归函数签名。
- 能解释为什么移动指针、弹栈、剪枝或状态转移不会漏解。
- 能主动写出至少 3 个边界用例。

</section>

<section class="language-panel python-topic-panel" data-lang-scope="true" data-lang="python" markdown="1">

## Python 模式：AI算子与Agent手撕

大模型核心算子（Softmax/RMSNorm/MHA/KV Cache）、RAG 融合与最小 Agent Loop 是 2026 Agent 岗最高频的非 LeetCode 手撕题。

这一专题集中覆盖 2026 大厂 Agent 面试中排名靠前的 AI 算子与运行时手写题。答题时务必先讲维度与不变量，再落代码，最后主动补一句 PyTorch 向量化/工程化演进（如 GQA、PagedAttention、Error Feedback）。

### Python 模板：数值稳定缩放点积注意力模板

统一展示先减最大值再做 exp 与归一化的稳定写法。

> 参考来源：2026 Agent 面试高频手撕归并（MHA / Softmax / KV Cache）


```python
import math

def stable_softmax(scores):
    m = max(scores)
    exps = [math.exp(s - m) for s in scores]
    total = sum(exps)
    return [e / total for e in exps]
```


相比纯算法题，AI 算子与 Agent Loop 更看重对数值稳定性、显存/上下文边界和异常熔断的工程直觉。

### 本专题逐题抓手

| 题目 | Python 主方法 | 时间 | 空间 | 本题抓手 |
|---|---|---|---|---|
| **[9001. 手写数值稳定Softmax与RMSNorm](../03-题解/18-AI算子与Agent手撕/9001-手写数值稳定Softmax与RMSNorm.md)** | 减最大值防溢出 + 均方根归一化 | O(n) | O(n) | 减最大值防溢出 + 均方根归一化：Softmax 先减 max(x) 保证指数不溢出，RMSNorm 用均方根缩放免去均值中心化。 |
| **[9002. 手写Multi-Head Attention(MHA)](../03-题解/18-AI算子与Agent手撕/9002-手写Multi-Head Attention%28MHA%29.md)** | QKV投影 + 多头拆分 + 缩放点积注意力 | O(L²·D) | O(H·L²) | QKV投影 + 多头拆分 + 缩放点积注意力：先按 (B, L, H, d_k) 拆头再转置为 (B, H, L, d_k)，缩放因子 1/sqrt(d_k) 稳定方差。 |
| **[9003. 手写带KV Cache的增量注意力](../03-题解/18-AI算子与Agent手撕/9003-手写带KV Cache的增量注意力.md)** | Decode 步增量拼接历史 K/V | O(L·D) / step | O(L·D) | Decode 步增量拼接历史 K/V：每步只对新生成的 1 个 token 计算 q_t/k_t/v_t，将 k_t/v_t 追加到缓存后与全部历史做点积。 |
| **[9004. 手写余弦相似度与RRF混合检索融合](../03-题解/18-AI算子与Agent手撕/9004-手写余弦相似度与RRF混合检索融合.md)** | 向量点积归一化 + 倒数排名融合 | O(M·K log K) | O(N) | 向量点积归一化 + 倒数排名融合：RRF 只依赖各路检索的排名名次而非原始打分尺度，score(d) = sum(1 / (k + rank))。 |
| **[9005. 手写最小可用ReAct Agent Loop](../03-题解/18-AI算子与Agent手撕/9005-手写最小可用ReAct Agent Loop.md)** | 消息历史状态循环 + 工具异常回灌 + 熔断 | O(max_steps) | O(max_steps) | 消息历史状态循环 + 工具异常回灌 + 熔断：每轮循环严格满足：调模型 → 无工具调用则收敛返回 → 有工具调用则校验执行并把结果/报错回填消息历史，受最大步数与连续失败熔断保护。 |

</section>
