<!-- {"difficulty": "简单", "method": "减最大值防溢出 + 均方根归一化", "time": "O(n)", "space": "O(n)", "invariant": "Softmax 先减 max(x) 保证指数不溢出，RMSNorm 用均方根缩放免去均值中心化", "track": "both", "priority": "P0", "category": "模型与训练", "legacy": "18-AI算子与Agent手撕"} -->

### 题目与约束

分别实现数值稳定的 Softmax 和带逐元素权重的 RMSNorm。

- **输入**　Softmax 接收向量 `x`。RMSNorm 另接收等长向量 `weight` 和正数 `eps`（示例取 `1e-6`）。
- **输出**　前者返回长度为 `n`、元素和约为 1 的概率向量，后者返回同长度的归一化结果。
- **约束**　`n >= 1`，输入均为有限数，平方和及归一化结果在双精度可表示范围内。不能假设 `exp(x[i])` 可表示。
- **样例**　`stableSoftmax([1000,1001])` 约为 `[0.268941,0.731059]`。`rmsNorm([2,2],[1,3],1e-6)` 约为 `[1,3]`。

### 思路推导

**Softmax 怎样把分数转成概率？**

先对每个分数取指数，再看它占总和的比例。分数很大时，直接计算指数可能溢出。我们可以先把所有分数都减去最大值 $m$，再算第 $i$ 个位置的概率。

$$p_i = \frac{e^{x_i-m}}{\sum_j e^{x_j-m}}$$

假设两个分数是 1000 和 1001。直接算 $e^{1000}$ 就会超出双精度浮点数的范围。换个顺序来算。

1. **减去最大值。** 两个数都减去 1001，得到 −1 和 0。
2. **取指数。** $e^{-1}$ 约为 0.367879，$e^0$ 等于 1，两者相加约为 1.367879。
3. **算占比。** 两项分别除以这个总和，得到约 26.89% 和 73.11%。

**为什么概率没变？** 每一项取指数后都比原来多了同一个因子 $e^{-m}$。分子和分母里的这个因子正好约掉。选最大值还有一个好处，最大的指数值恰好是 1，其他项都不超过 1。即使很小的项下溢为 0，分母也至少是 1。

**RMSNorm 怎样缩放一组数？**

两个数 1 和 −7 的平均值是 −3，但我们想知道的是它们的大小。先平方再求平均，正负数就不会互相抵消。最后开平方，结果与输入的单位相同。这个量叫均方根，简称 RMS。

RMSNorm 先用同一个尺度缩放所有分量，再用训练得到的权重分别调整每一项。假设这两个权重是 2 和 3。

1. **求均方。** 1 和 −7 的平方是 1 和 49，两者的平均值是 25。
2. **开平方。** 25 的平方根是 5。实际计算时，先给 25 加上 0.000001 再开平方，结果仍约为 5。这样即使输入全是 0，也不会除以零。
3. **归一化。** 1 和 −7 都除以刚才的结果，得到约 0.2 和 −1.4。
4. **逐项加权。** 第一项乘 2，第二项乘 3，最终得到约 0.4 和 −4.2。

再看题目中的 `[2, 2]`。RMSNorm 直接除以约 2，得到约 `[1, 1]`，乘上权重 `[1, 3]` 后得到约 `[1, 3]`。如果换成 LayerNorm，先减去均值 2，两项就都变成了 0（不计偏置）。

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
