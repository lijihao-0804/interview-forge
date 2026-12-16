### 题目与约束

请分别实现两个大模型最基础的核心算子：
1. **数值稳定 Softmax**：给定一维浮点数向量 `x`，返回概率分布，要求大数值输入（如 `[1000.0, 1001.0]`）不发生 `exp` 上溢（`NaN/Inf`）。
2. **RMSNorm**：给定向量 `x`、可学习缩放权重 `weight` 与平滑项 `eps = 1e-6`，返回 `x / sqrt(mean(x^2) + eps) * weight`。

### 思路推导

1. **Softmax 数值稳定性**：由于 $\text{softmax}(x)_i = \frac{e^{x_i - m}}{\sum_j e^{x_j - m}}$ 对任意常数 $m$ 恒等，取 $m = \max(x)$ 可使所有指数项 $\le 0$，彻底杜绝上溢且至少有一项为 $e^0 = 1$（分母不会下溢为 0）。
2. **RMSNorm vs LayerNorm**：现代大模型（LLaMA / Qwen / DeepSeek）普遍用 RMSNorm 替代 LayerNorm，去掉了减均值操作，只按均方根缩放再乘可学习权重，减少一次统计量扫描且效果等价。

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

### 复杂度

时间复杂度 `O(n)`，空间复杂度 `O(n)`。核心不变量：Softmax 先减 max(x) 保证指数不溢出，RMSNorm 用均方根缩放免去均值中心化。

### 易错点与扩展

- 直接 `math.exp(1000)` 会立刻溢出抛出 `OverflowError`，必须先减去 `max(x)`。
- RMSNorm 里 `eps` 必须加在开根号内部（`sqrt(mean_sq + eps)`）而不是外部，防止输入全零时梯度发散。
