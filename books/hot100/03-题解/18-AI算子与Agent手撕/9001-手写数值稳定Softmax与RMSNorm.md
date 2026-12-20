# 9001. 手写数值稳定Softmax与RMSNorm

[← AI算子与Agent手撕专题](../../02-专题/18-AI算子与Agent手撕.md) · [总目录](../../../../README.md) · [复习清单](../../00-总览/03-复习清单.md)

<div class="meta-badges problem-meta-common" aria-label="公共题目信息"><span class="mb diff-简单"><span class="mb-k">难度</span><b>简单</b></span></div>

<div class="meta-badges problem-meta legacy-problem-meta" data-hide-in-language="python" aria-label="Java 及同源语言解题信息"><span class="mb"><span class="mb-k">Java 主方法</span><b>减最大值防溢出 + 均方根归一化</b></span><span class="mb"><span class="mb-k">时间</span><b>O(n)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(n)</b></span></div>

<div class="meta-badges problem-meta" data-lang-scope="true" data-lang="python" aria-label="Python 解题信息"><span class="mb"><span class="mb-k">Python 主方法</span><b>减最大值防溢出 + 均方根归一化</b></span><span class="mb"><span class="mb-k">时间</span><b>O(n)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(n)</b></span></div>


## 题目与约束

请分别实现两个大模型最基础的核心算子：
1. **数值稳定 Softmax**：给定一维浮点数向量 `x`，返回概率分布，要求大数值输入（如 `[1000.0, 1001.0]`）不发生 `exp` 上溢（`NaN/Inf`）。
2. **RMSNorm**：给定向量 `x`、可学习缩放权重 `weight` 与平滑项 `eps = 1e-6`，返回 `x / sqrt(mean(x^2) + eps) * weight`。

<section class="legacy-solution-panel java-solution-panel" data-hide-in-language="python" data-legacy-scope="true" markdown="1">

## Java 完整推导



### Java 核心不变量



> Softmax 先减 max(x) 保证指数不溢出，RMSNorm 用均方根缩放免去均值中心化。

## 完整推导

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

</section>

<section class="language-panel" data-lang-scope="true" data-lang="python" markdown="1">

## Python 完整推导

### 核心思路

1. **Softmax 数值稳定性**：由于 $\text{softmax}(x)_i = \frac{e^{x_i - m}}{\sum_j e^{x_j - m}}$ 对任意常数 $m$ 恒等，取 $m = \max(x)$ 可使所有指数项 $\le 0$，彻底杜绝上溢且至少有一项为 $e^0 = 1$（分母不会下溢为 0）。
2. **RMSNorm vs LayerNorm**：现代大模型（LLaMA / Qwen / DeepSeek）普遍用 RMSNorm 替代 LayerNorm，去掉了减均值操作，只按均方根缩放再乘可学习权重，减少一次统计量扫描且效果等价。

### Python 实现

> 参考来源：2026 Agent 真实面经高频手撕补全（Hot100 扩展）
>
> 基于 2026 真实面经高频手撕统计补充的 Java + Python 双语教学实现。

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
```

本题围绕「减最大值防溢出 + 均方根归一化」展开，核心不变量为：Softmax 先减 max(x) 保证指数不溢出，RMSNorm 用均方根缩放免去均值中心化。写出主循环后务必核对边界与异常输入。

### 复杂度

- 时间复杂度：`O(n)`。
- 空间复杂度：`O(n)`。

时间复杂度 O(n)，空间复杂度 O(n)；核心围绕「减最大值防溢出 + 均方根归一化」避免冗余扫描。

</section>

<!--bottom-nav-->
<div class="problem-nav">
<a class="problem-nav-btn" href="../17-技巧/0287-寻找重复数.html" target="_blank" rel="noopener noreferrer">← 上一题</a>
<a class="problem-nav-btn" href="../../../../index.html">🏠 回到 Hot 100 目录</a>
<a class="problem-nav-btn primary" href="../18-AI算子与Agent手撕/9002-手写Multi-Head Attention(MHA).html" target="_blank" rel="noopener noreferrer">下一题 →</a>
</div>
<!--/bottom-nav-->
