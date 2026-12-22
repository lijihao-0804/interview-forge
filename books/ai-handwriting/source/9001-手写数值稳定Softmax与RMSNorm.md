<!-- {"difficulty": "简单", "method": "减最大值防溢出 + 均方根归一化", "time": "O(n)", "space": "O(n)", "invariant": "Softmax 先减 max(x) 保证指数不溢出，RMSNorm 用均方根缩放免去均值中心化", "track": "both", "priority": "P0", "category": "模型与训练", "legacy": "18-AI算子与Agent手撕"} -->

### 题目与约束

分别实现数值稳定的 Softmax 和带逐元素权重的 RMSNorm。

- **输入**　Softmax 接收向量 `x`。RMSNorm 另接收等长向量 `weight` 和正数 `eps`（示例取 `1e-6`）。
- **输出**　前者返回长度为 `n`、元素和约为 1 的概率向量，后者返回同长度的归一化结果。
- **约束**　`n >= 1`，输入均为有限数，平方和及归一化结果在双精度可表示范围内。不能假设 `exp(x[i])` 可表示。
- **样例**　`stableSoftmax([1000,1001])` 约为 `[0.268941,0.731059]`。`rmsNorm([2,2],[1,3],1e-6)` 约为 `[1,3]`。

### 思路推导

Softmax 的分子和分母同乘 `exp(-m)` 不改变比值。取 `m = max(x)`，直接计算 `e[i] = exp(x[i] - m)`，再返回 `e[i] / sum(e)`。所有指数的自变量都不大于零，至少一项指数值为 1，所以即使小项下溢，分母也不会为零。

RMSNorm 计算 `x[i] * weight[i] / sqrt(mean(x²) + eps)`。把 `eps` 放在根号内，全零输入也有正分母。它保留了输入的均值信息。以非零常量向量为例，LayerNorm 减均值后得到全零（不计仿射偏置），RMSNorm 仍有非零分量（权重全为 1 时）。

### 复杂度与边界

两个算子各用 `O(n)` 时间，含输出占 `O(n)` 空间。Java 复用输出数组保存指数值，Python 另存一份指数列表。

### Java 实现

```java
class Solution {
    public double[] stableSoftmax(double[] x) {
        double maxVal = Double.NEGATIVE_INFINITY;
        for (double v : x) maxVal = Math.max(maxVal, v);
        double[] out = new double[x.length];
        double sum = 0.0;
        for (int i = 0; i < x.length; i++) {
            out[i] = Math.exp(x[i] - maxVal);
            sum += out[i];
        }
        for (int i = 0; i < x.length; i++) out[i] /= sum;
        return out;
    }

    public double[] rmsNorm(double[] x, double[] weight, double eps) {
        double sqSum = 0.0;
        for (double v : x) sqSum += v * v;
        double invRms = 1.0 / Math.sqrt(sqSum / x.length + eps);
        double[] out = new double[x.length];
        for (int i = 0; i < x.length; i++) {
            out[i] = x[i] * invRms * weight[i];
        }
        return out;
    }
}
```

### Python 实现

```python
import math
from typing import List


class Solution:
    def stableSoftmax(self, x: List[float]) -> List[float]:
        max_val = max(x)
        exps = [math.exp(v - max_val) for v in x]
        total = sum(exps)
        return [e / total for e in exps]

    def rmsNorm(self, x: List[float], weight: List[float], eps: float = 1e-6) -> List[float]:
        mean_sq = sum(v * v for v in x) / len(x)
        inv_rms = 1.0 / math.sqrt(mean_sq + eps)
        return [v * inv_rms * w for v, w in zip(x, weight)]


s = Solution()
a = s.stableSoftmax([1000, 1001])
assert math.isclose(a[0], 1 / (1 + math.e)) and math.isclose(sum(a), 1)
assert s.rmsNorm([0, 0], [1, 3]) == [0, 0]
assert math.isclose(s.rmsNorm([2, 2], [1, 3])[1], 3, rel_tol=1e-6)
```
