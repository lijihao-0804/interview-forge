# 9002. 手写Multi-Head Attention(MHA)

[← AI算子与Agent手撕专题](../../02-专题/18-AI算子与Agent手撕.md) · [总目录](../../../../README.md) · [复习清单](../../00-总览/03-复习清单.md)

<div class="meta-badges problem-meta-common" aria-label="公共题目信息"><span class="mb diff-中等"><span class="mb-k">难度</span><b>中等</b></span></div>

<div class="meta-badges problem-meta legacy-problem-meta" data-hide-in-language="python" aria-label="Java 及同源语言解题信息"><span class="mb"><span class="mb-k">Java 主方法</span><b>QKV投影 + 多头拆分 + 缩放点积注意力</b></span><span class="mb"><span class="mb-k">时间</span><b>O(L²·D)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(H·L²)</b></span></div>

<div class="meta-badges problem-meta" data-lang-scope="true" data-lang="python" aria-label="Python 解题信息"><span class="mb"><span class="mb-k">Python 主方法</span><b>QKV投影 + 多头拆分 + 缩放点积注意力</b></span><span class="mb"><span class="mb-k">时间</span><b>O(L²·D)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(H·L²)</b></span></div>


## 题目与约束

2026 字节/阿里/快手全榜第 2 高频手撕题：实现标准 **Multi-Head Attention (MHA)** 前向计算，支持可选 Causal Mask（因果掩码），并口述每一步的张量维度变化。

- 输入：`x` 形状 `(L, D)`（或带 batch `(B, L, D)`），头数 `num_heads`，要求 `D % num_heads == 0`。
- 输出：同形状 `(L, D)`（或 `(B, L, D)`）。

<section class="legacy-solution-panel java-solution-panel" data-hide-in-language="python" data-legacy-scope="true" markdown="1">

## Java 完整推导



### Java 核心不变量



> 先按 (B, L, H, d_k) 拆头再转置为 (B, H, L, d_k)，缩放因子 1/sqrt(d_k) 稳定方差。

## 完整推导

### 思路推导

面试写代码前先 30 秒口述维度链路：
1. **线性映射**：输入 $X \in \mathbb{R}^{L \times D}$ 经 $W_Q, W_K, W_V$ 映射为 $Q, K, V \in \mathbb{R}^{L \times D}$。
2. **多头拆分**：把 $D$ 拆为 $H \times d_k$，每个头独立拿到 $(L, d_k)$。
3. **缩放点积**：对每个头计算 $S = \frac{QK^\top}{\sqrt{d_k}} \in \mathbb{R}^{L \times L}$；若有因果掩码，将上三角（未来位置）置为 `-1e9`（或 `-inf`），再按最后一维做数值稳定 Softmax 得注意力权重 $A$。
4. **加权拼接与输出投影**：计算 $A V \in \mathbb{R}^{L \times d_k}$，沿特征维拼接所有头还原为 $(L, D)$，最后乘 $W_O$ 输出。

### Java 实现

```java
class MultiHeadAttention {
    private final int dModel;
    private final int numHeads;
    private final int dK;

    public MultiHeadAttention(int dModel, int numHeads) {
        if (dModel % numHeads != 0) throw new IllegalArgumentException("dModel must be divisible by numHeads");
        this.dModel = dModel;
        this.numHeads = numHeads;
        this.dK = dModel / numHeads;
    }

    // 输入已投影的 Q, K, V，形状均为 [L][dModel]，演示纯 Java 核心多头注意力计算
    public double[][] forward(double[][] Q, double[][] K, double[][] V, boolean causalMask) {
        int L = Q.length;
        double[][] out = new double[L][dModel];
        double scale = 1.0 / Math.sqrt(dK);

        for (int h = 0; h < numHeads; h++) {
            int offset = h * dK;
            for (int i = 0; i < L; i++) {
                double[] scores = new double[L];
                double maxScore = Double.NEGATIVE_INFINITY;
                for (int j = 0; j < L; j++) {
                    if (causalMask && j > i) {
                        scores[j] = -1e9;
                    } else {
                        double dot = 0.0;
                        for (int k = 0; k < dK; k++) {
                            dot += Q[i][offset + k] * K[j][offset + k];
                        }
                        scores[j] = dot * scale;
                    }
                    maxScore = Math.max(maxScore, scores[j]);
                }
                double sumExp = 0.0;
                for (int j = 0; j < L; j++) {
                    scores[j] = Math.exp(scores[j] - maxScore);
                    sumExp += scores[j];
                }
                for (int j = 0; j < L; j++) {
                    double weight = scores[j] / sumExp;
                    for (int k = 0; k < dK; k++) {
                        out[i][offset + k] += weight * V[j][offset + k];
                    }
                }
            }
        }
        return out;
    }
}
```

### 复杂度

时间复杂度 `O(L²·D)`，空间复杂度 `O(H·L²)`。核心不变量：先按 (B, L, H, d_k) 拆头再转置为 (B, H, L, d_k)，缩放因子 1/sqrt(d_k) 稳定方差。

### 易错点与扩展

- PyTorch 面试版中 `transpose(1, 2)` 之后必须调用 `.contiguous().view(B, L, D)`，否则会因内存不连续报错。
- 缩放因子必须除以 `sqrt(d_k)`（单头维度），不是 `sqrt(d_model)`；掩码必须在 Softmax 之前施加。

</section>

<section class="language-panel" data-lang-scope="true" data-lang="python" markdown="1">

## Python 完整推导

### 核心思路

面试写代码前先 30 秒口述维度链路：

1. **线性映射**：输入 $X \in \mathbb{R}^{L \times D}$ 经 $W_Q, W_K, W_V$ 映射为 $Q, K, V \in \mathbb{R}^{L \times D}$。
2. **多头拆分**：把 $D$ 拆为 $H \times d_k$，每个头独立拿到 $(L, d_k)$。
3. **缩放点积**：对每个头计算 $S = \frac{QK^\top}{\sqrt{d_k}} \in \mathbb{R}^{L \times L}$；若有因果掩码，将上三角（未来位置）置为 `-1e9`（或 `-inf`），再按最后一维做数值稳定 Softmax 得注意力权重 $A$。
4. **加权拼接与输出投影**：计算 $A V \in \mathbb{R}^{L \times d_k}$，沿特征维拼接所有头还原为 $(L, D)$，最后乘 $W_O$ 输出。

### Python 实现

> 参考来源：2026 Agent 真实面经高频手撕补全（Hot100 扩展）
>
> 基于 2026 真实面经高频手撕统计补充的 Java + Python 双语教学实现。

```python
import math
from typing import List


class Solution:
    def multiHeadAttention(
        self,
        Q: List[List[float]],
        K: List[List[float]],
        V: List[List[float]],
        num_heads: int,
        causal_mask: bool = False,
    ) -> List[List[float]]:
        seq_len = len(Q)
        d_model = len(Q[0])
        d_k = d_model // num_heads
        scale = 1.0 / math.sqrt(d_k)
        out = [[0.0] * d_model for _ in range(seq_len)]

        for h in range(num_heads):
            offset = h * d_k
            for i in range(seq_len):
                scores = []
                for j in range(seq_len):
                    if causal_mask and j > i:
                        scores.append(-1e9)
                    else:
                        dot = sum(Q[i][offset + k] * K[j][offset + k] for k in range(d_k))
                        scores.append(dot * scale)
                max_s = max(scores)
                exps = [math.exp(s - max_s) for s in scores]
                total = sum(exps)
                for j in range(seq_len):
                    w = exps[j] / total
                    for k in range(d_k):
                        out[i][offset + k] += w * V[j][offset + k]
        return out
```

本题围绕「QKV投影 + 多头拆分 + 缩放点积注意力」展开，核心不变量为：先按 (B, L, H, d_k) 拆头再转置为 (B, H, L, d_k)，缩放因子 1/sqrt(d_k) 稳定方差。写出主循环后务必核对边界与异常输入。

### 复杂度

- 时间复杂度：`O(L²·D)`。
- 空间复杂度：`O(H·L²)`。

时间复杂度 O(L²·D)，空间复杂度 O(H·L²)；核心围绕「QKV投影 + 多头拆分 + 缩放点积注意力」避免冗余扫描。

</section>

<!--bottom-nav-->
<div class="problem-nav">
<a class="problem-nav-btn" href="../18-AI算子与Agent手撕/9001-手写数值稳定Softmax与RMSNorm.html" target="_blank" rel="noopener noreferrer">← 上一题</a>
<a class="problem-nav-btn" href="../../../../index.html">🏠 回到 Hot 100 目录</a>
<a class="problem-nav-btn primary" href="../18-AI算子与Agent手撕/9003-手写带KV Cache的增量注意力.html" target="_blank" rel="noopener noreferrer">下一题 →</a>
</div>
<!--/bottom-nav-->
