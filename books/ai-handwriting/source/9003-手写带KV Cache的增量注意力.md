<!-- {"difficulty": "中等", "method": "Decode 步增量拼接历史 K/V", "time": "O(L·D) / step", "space": "O(L·D)", "invariant": "每步只对新生成的 1 个 token 计算 q_t/k_t/v_t，将 k_t/v_t 追加到缓存后与全部历史做点积", "track": "both", "priority": "P1", "category": "模型与训练", "legacy": "18-AI算子与Agent手撕"} -->

### 题目与约束

实现单头 `KVCacheAttention`，对同一序列连续调用 `step`。

- **输入**　每步传入当前 token 已投影的三个向量 `q,k,v`。
- **输出**　返回当前查询对从首步到本步所有值向量的加权和，长度为 `D`。
- **约束**　缓存初始为空，三个向量维度固定且 `D > 0`，点积有限。调用方可在返回后复用输入数组。新序列使用新实例。
- **样例**　依次调用 `step([0],[1],[2])`、`step([0],[3],[6])`，依次返回 `[2]`、`[4]`。

### 思路推导

预填充阶段可以并行处理提示词并保存各层的键和值。这里从空缓存逐步演示解码。先复制并追加当前的 `k,v`，再对所有缓存位置计算 `dot(q,k[i]) / sqrt(D)`，减最大值后做 Softmax，用所得权重加权 `v[i]`。这样第一步就能看到自己，缓存中没有未来位置，也无需保留历史查询。

样例中查询为零，两个位置的权重各为一半。若只保存调用方数组的引用，下次改写缓冲区时历史值也会改变。

### 复杂度与边界

含当前步的长度为 `L` 时，单步用时 `O(LD)`，临时空间 `O(L+D)`，缓存占 `O(LD)`。生成整段仍需 `O(L²D)` 的注意力计算。缓存省去了历史键值的重复投影。

单序列多层缓存的原始字节数约为 `2 × 层数 × KV头数 × L × 每头维度 × 每元素字节数`。GQA 可减少 KV 头数。复用前缀缓存时，模型与位置等条件相同也只能沿用首个变化位置之前的共同前缀。

### Java 实现

```java
import java.util.*;

class KVCacheAttention {
    private final List<double[]> cacheK = new ArrayList<>();
    private final List<double[]> cacheV = new ArrayList<>();

    public double[] step(double[] q, double[] k, double[] v) {
        cacheK.add(k.clone());
        cacheV.add(v.clone());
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

### Python 实现

```python
import math
from typing import List


class KVCacheAttention:
    def __init__(self):
        self.cache_k = []
        self.cache_v = []

    def step(self, q: List[float], k: List[float], v: List[float]) -> List[float]:
        self.cache_k.append(k.copy())
        self.cache_v.append(v.copy())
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


a = KVCacheAttention()
v = [2]
assert a.step([0], [1], v) == [2]
v[0] = 6
assert a.step([0], [3], v) == [4]
```
