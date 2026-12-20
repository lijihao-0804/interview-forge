# 9003. 手写带KV Cache的增量注意力

[← AI算子与Agent手撕专题](../../02-专题/18-AI算子与Agent手撕.md) · [总目录](../../../../README.md) · [复习清单](../../00-总览/03-复习清单.md)

<div class="meta-badges problem-meta-common" aria-label="公共题目信息"><span class="mb diff-中等"><span class="mb-k">难度</span><b>中等</b></span></div>

<div class="meta-badges problem-meta legacy-problem-meta" data-hide-in-language="python" aria-label="Java 及同源语言解题信息"><span class="mb"><span class="mb-k">Java 主方法</span><b>Decode 步增量拼接历史 K/V</b></span><span class="mb"><span class="mb-k">时间</span><b>O(L·D) / step</b></span><span class="mb"><span class="mb-k">空间</span><b>O(L·D)</b></span></div>

<div class="meta-badges problem-meta" data-lang-scope="true" data-lang="python" aria-label="Python 解题信息"><span class="mb"><span class="mb-k">Python 主方法</span><b>Decode 步增量拼接历史 K/V</b></span><span class="mb"><span class="mb-k">时间</span><b>O(L·D) / step</b></span><span class="mb"><span class="mb-k">空间</span><b>O(L·D)</b></span></div>


## 题目与约束

在大模型 Decode（自回归生成）阶段，每生成 1 个新 token 时，如果重算全序列的 K、V 会浪费大量算力。请实现一个带 **KV Cache** 的单步增量注意力类 `KVCacheAttention`，支持连续调用 `step(q_t, k_t, v_t)` 返回当前步的注意力输出向量。

<section class="legacy-solution-panel java-solution-panel" data-hide-in-language="python" data-legacy-scope="true" markdown="1">

## Java 完整推导



### Java 核心不变量



> 每步只对新生成的 1 个 token 计算 q_t/k_t/v_t，将 k_t/v_t 追加到缓存后与全部历史做点积。

## 完整推导

### 思路推导

1. **Prefill 与 Decode 分离**：Prefill 阶段处理整段 Prompt 并填充初始 KV Cache；Decode 阶段每次只进来 1 个新 token 的 `q_t, k_t, v_t`。
2. **增量更新**：把 `k_t`、`v_t` 追加到 `cache_k`、`cache_v`，计算 `q_t` 与 `cache_k` 中所有历史键的缩放点积，Softmax 后加权求和 `cache_v`，单步复杂度从 $O(L^2 D)$ 降为 $O(L D)$。
3. **工程延伸**：面试常追问显存占用 $2 \times \text{layers} \times H_{kv} \times L \times d_k \times \text{bytes}$，以及用 GQA / PagedAttention / Prefix Caching 优化。

### Java 实现

```java
class KVCacheAttention {
    private final List<double[]> cacheK = new ArrayList<>();
    private final List<double[]> cacheV = new ArrayList<>();

    public double[] step(double[] q, double[] k, double[] v) {
        cacheK.add(k);
        cacheV.add(v);
        int len = cacheK.size();
        int d = q.length;
        double scale = 1.0 / Math.sqrt(d);
        double[] scores = new double[len];
        double maxS = Double.NEGATIVE_INFINITY;
        for (int i = 0; i < len; i++) {
            double dot = 0.0;
            double[] ki = cacheK.get(i);
            for (int j = 0; j < d; j++) dot += q[j] * ki[j];
            scores[i] = dot * scale;
            maxS = Math.max(maxS, scores[i]);
        }
        double sumExp = 0.0;
        for (int i = 0; i < len; i++) {
            scores[i] = Math.exp(scores[i] - maxS);
            sumExp += scores[i];
        }
        double[] out = new double[d];
        for (int i = 0; i < len; i++) {
            double w = scores[i] / sumExp;
            double[] vi = cacheV.get(i);
            for (int j = 0; j < d; j++) out[j] += w * vi[j];
        }
        return out;
    }
}
```

### 复杂度

时间复杂度 `O(L·D) / step`，空间复杂度 `O(L·D)`。核心不变量：每步只对新生成的 1 个 token 计算 q_t/k_t/v_t，将 k_t/v_t 追加到缓存后与全部历史做点积。

### 易错点与扩展

- KV Cache 只缓存 K 和 V，**不缓存 Q**，因为历史 token 的 Q 在后续 Decode 步骤永远不会被再次使用。
- 多轮 Agent 对话中若动态修改系统提示前缀（例如插入当前时间戳），会导致 Prefix Cache 全部失效。

</section>

<section class="language-panel" data-lang-scope="true" data-lang="python" markdown="1">

## Python 完整推导

### 核心思路

1. **Prefill 与 Decode 分离**：Prefill 阶段处理整段 Prompt 并填充初始 KV Cache；Decode 阶段每次只进来 1 个新 token 的 `q_t, k_t, v_t`。
2. **增量更新**：把 `k_t`、`v_t` 追加到 `cache_k`、`cache_v`，计算 `q_t` 与 `cache_k` 中所有历史键的缩放点积，Softmax 后加权求和 `cache_v`，单步复杂度从 $O(L^2 D)$ 降为 $O(L D)$。
3. **工程延伸**：面试常追问显存占用 $2 \times \text{layers} \times H_{kv} \times L \times d_k \times \text{bytes}$，以及用 GQA / PagedAttention / Prefix Caching 优化。

### Python 实现

> 参考来源：2026 Agent 真实面经高频手撕补全（Hot100 扩展）
>
> 基于 2026 真实面经高频手撕统计补充的 Java + Python 双语教学实现。

```python
import math
from typing import List


class KVCacheAttention:
    def __init__(self):
        self.cache_k = []
        self.cache_v = []

    def step(self, q: List[float], k: List[float], v: List[float]) -> List[float]:
        self.cache_k.append(k)
        self.cache_v.append(v)
        scale = 1.0 / math.sqrt(len(q))
        scores = [sum(a * b for a, b in zip(q, ki)) * scale for ki in self.cache_k]
        max_s = max(scores)
        exps = [math.exp(s - max_s) for s in scores]
        total = sum(exps)
        d = len(q)
        out = [0.0] * d
        for e, vi in zip(exps, self.cache_v):
            w = e / total
            for j in range(d):
                out[j] += w * vi[j]
        return out
```

本题围绕「Decode 步增量拼接历史 K/V」展开，核心不变量为：每步只对新生成的 1 个 token 计算 q_t/k_t/v_t，将 k_t/v_t 追加到缓存后与全部历史做点积。写出主循环后务必核对边界与异常输入。

### 复杂度

- 时间复杂度：`O(L·D) / step`。
- 空间复杂度：`O(L·D)`。

时间复杂度 O(L·D) / step，空间复杂度 O(L·D)；核心围绕「Decode 步增量拼接历史 K/V」避免冗余扫描。

</section>

<!--bottom-nav-->
<div class="problem-nav">
<a class="problem-nav-btn" href="../18-AI算子与Agent手撕/9002-手写Multi-Head Attention(MHA).html" target="_blank" rel="noopener noreferrer">← 上一题</a>
<a class="problem-nav-btn" href="../../../../index.html">🏠 回到 Hot 100 目录</a>
<a class="problem-nav-btn primary" href="../18-AI算子与Agent手撕/9004-手写余弦相似度与RRF混合检索融合.html" target="_blank" rel="noopener noreferrer">下一题 →</a>
</div>
<!--/bottom-nav-->
