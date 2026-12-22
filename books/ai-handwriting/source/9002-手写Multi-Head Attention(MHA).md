<!-- {"difficulty": "中等", "method": "QKV投影 + 多头拆分 + 缩放点积注意力", "time": "O(LD² + L²D)", "space": "O(LD)", "invariant": "先按 (B, L, H, d_k) 拆头再转置为 (B, H, L, d_k)，缩放因子 1/sqrt(d_k) 稳定方差", "track": "both", "priority": "P0", "category": "模型与训练", "legacy": "18-AI算子与Agent手撕"} -->

### 题目与约束

实现单条序列的多头自注意力前向计算，并支持因果掩码。

- **输入**　`X` 的形状为 `(L,D)`，四个投影矩阵 `Wq,Wk,Wv,Wo` 均为 `(D,D)`，另给头数 `H` 与布尔开关 `causal`。
- **输出**　拼接各头并做输出投影后的 `(L,D)` 矩阵。
- **约束**　`L,D,H` 均为正整数，`D % H == 0`。不加偏置和 dropout，假设未掩码的点积和投影结果有限。开启掩码时位置 `i` 只看 `j <= i`。
- **样例**　`X=[[2,4],[6,8]]`，`H=2`，`Wq,Wk` 全零，`Wv,Wo` 为单位矩阵。开启掩码得到 `[[2,4],[4,6]]`，关闭得到 `[[4,6],[4,6]]`。

### 思路推导

1. 右乘三个权重得到 `Q,K,V`。令 `d = D/H`，每头取连续的 `d` 列。批处理时等价于从 `(B,L,D)` 拆成 `(B,L,H,d)`，再交换中间两轴。
2. 每头逐行计算 `score[j] = dot(q[i],k[j]) / sqrt(d)`。若各维乘积独立且方差为 1，求和的方差为 `d`，缩放后恢复为 1。
3. 先把未来位置设为负无穷，再减行最大值做 Softmax。固定的负常数可能比合法分数还大。样例中所有可见分数相同，所以每行取可见值的平均。
4. 用权重对本头的 `V` 加权求和，按头号拼接后右乘 `Wo`。张量实现合头时需先交换回序列轴与头轴，非连续布局可用 `reshape` 或 `contiguous().view(...)`。

### 复杂度与边界

四次投影用时 `O(LD²)`，注意力用时 `O(L²D)`。实现逐行处理分数，含投影结果和输出占 `O(LD)` 工作空间，输入权重另占 `O(D²)`。若保存全部头的权重矩阵，还需 `O(HL²)` 空间。

### Java 实现

```java
class MultiHeadAttention {
    private final int dModel;
    private final int numHeads;
    private final int dK;

    public MultiHeadAttention(int dModel, int numHeads) {
        if (numHeads <= 0 || dModel <= 0 || dModel % numHeads != 0) throw new IllegalArgumentException("dModel must be divisible by numHeads");
        this.dModel = dModel;
        this.numHeads = numHeads;
        this.dK = dModel / numHeads;
    }

    private double[][] project(double[][] x, double[][] w) {
        double[][] y = new double[x.length][dModel];
        for (int i = 0; i < x.length; i++)
            for (int k = 0; k < dModel; k++)
                for (int t = 0; t < dModel; t++)
                    y[i][t] += x[i][k] * w[k][t];
        return y;
    }

    public double[][] forward(double[][] x, double[][] wq, double[][] wk,
                              double[][] wv, double[][] wo, boolean causal) {
        return project(forward(project(x, wq), project(x, wk), project(x, wv), causal), wo);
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
                        scores[j] = Double.NEGATIVE_INFINITY;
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

### Python 实现

```python
import math

class Solution:
    def forward(self, x, wq, wk, wv, wo, num_heads, causal_mask=False):
        def project(rows, w):
            cols = list(zip(*w))
            return [[sum(a*b for a, b in zip(row, col)) for col in cols]
                    for row in rows]

        q, k, v = (project(x, w) for w in (wq, wk, wv))
        return project(self.multiHeadAttention(q, k, v, num_heads, causal_mask), wo)

    def multiHeadAttention(self, Q, K, V, num_heads, causal_mask=False):
        n, d = len(Q), len(Q[0])
        if num_heads <= 0 or d % num_heads:
            raise ValueError("invalid head count")
        dk = d // num_heads
        scale = 1 / math.sqrt(dk)
        ans = [[] for _ in range(n)]

        def softmax(scores):
            m = max(scores)
            exps = [math.exp(s - m) for s in scores]
            total = sum(exps)
            return [e / total for e in exps]

        for h in range(num_heads):
            start, end = h * dk, (h + 1) * dk

            q = [row[start:end] for row in Q]
            k = [row[start:end] for row in K]
            v = [row[start:end] for row in V]

            for i in range(n):
                scores = [
                    sum(a * b for a, b in zip(q[i], k[j])) * scale
                    if not causal_mask or j <= i
                    else float("-inf")
                    for j in range(n)
                ]

                weights = softmax(scores)

                output = [
                    sum(weights[j] * v[j][t] for j in range(n))
                    for t in range(dk)
                ]

                ans[i].extend(output)

        return ans


s = Solution()
x = [[2, 4], [6, 8]]
z, eye = [[0, 0], [0, 0]], [[1, 0], [0, 1]]
assert s.forward(x, z, z, eye, eye, 2, True) == [[2, 4], [4, 6]]
assert s.forward(x, z, z, eye, eye, 2) == [[4, 6], [4, 6]]
assert s.multiHeadAttention([[1], [1]], [[-2e9], [0]], [[2], [8]], 1, True)[0] == [2]
```
