### 题目与约束

2026 字节/阿里/快手全榜第 2 高频手撕题：实现标准 **Multi-Head Attention (MHA)** 前向计算，支持可选 Causal Mask（因果掩码），并口述每一步的张量维度变化。

- 输入：`x` 形状 `(L, D)`（或带 batch `(B, L, D)`），头数 `num_heads`，要求 `D % num_heads == 0`。
- 输出：同形状 `(L, D)`（或 `(B, L, D)`）。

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
