### 题目与约束

在大模型 Decode（自回归生成）阶段，每生成 1 个新 token 时，如果重算全序列的 K、V 会浪费大量算力。请实现一个带 **KV Cache** 的单步增量注意力类 `KVCacheAttention`，支持连续调用 `step(q_t, k_t, v_t)` 返回当前步的注意力输出向量。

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
