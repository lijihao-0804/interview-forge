<!-- {"category":"算法变式","difficulty":"中等","track":"both","priority":"P1","method":"五进制编码与拒绝采样","time":"O(1)","space":"O(1)","invariant":"只保留数量能被七整除的等概率格子。"} -->
### 题目与约束

输入可调用对象 rand5，每次独立均匀返回 1 到 5 的整数。只用它作随机源，实现 rand7，每次均匀返回 1 到 7。允许重试，要求期望调用次数为常数。

例：随机源依次给出 5、5、2、3。第一对编码为 24，丢弃。第二对编码为 7，返回 1。

### 思路推导

各次结果减一后分别作为五进制高位和低位。编码 5a+b 与 25 种有序对一一对应。保留 0 到 20，每个余数 r 恰有 r、r+7、r+14 三个原像。接受条件下每个结果概率为 3/21。重试使用全新的独立样本，因此最终仍均匀。

### Python 实现

```python
from collections import Counter

def rand7(rand5):
    while True:
        cell = 5 * (rand5() - 1) + (rand5() - 1)
        if cell < 21:
            return cell % 7 + 1

source = iter([5, 5, 2, 3])
assert rand7(source.__next__) == 1

# 穷举首轮，每个拒绝格都附上一对保证能接受的备用输入
counts = Counter()
rejected = 0
for a in range(1, 6):
    for b in range(1, 6):
        source = iter([a, b, 1, 1])
        result = rand7(source.__next__)
        rest = list(source)
        if rest:
            assert rest == [1, 1]
            counts[result] += 1
        else:
            assert result == 1
            rejected += 1
assert rejected == 4 and counts == Counter({i: 3 for i in range(1, 8)})
```

### 复杂度

每轮接受概率 21/25，期望轮数 25/21，期望调用 rand5 共 50/21 次。期望时间 O(1)，最坏轮数无上界，额外空间 O(1)。

### 易错点与扩展

- 直接对 25 个格子取模时，前四个余数各出现四次，后三个各三次。
- 两次结果直接相加也不均匀，例如和为 2 只有一种组合，和为 6 有五种。测试可先穷举格子，再考虑统计抽样。
