# 9006. 带TTL过期的线程安全LRU缓存

[← 并发与工程手撕专题](../../02-专题/19-并发与工程手撕.md) · [总目录](../../../../README.md) · [复习清单](../../00-总览/03-复习清单.md)

<div class="meta-badges problem-meta-common" aria-label="公共题目信息"><span class="mb diff-中等"><span class="mb-k">难度</span><b>中等</b></span></div>

<div class="meta-badges problem-meta legacy-problem-meta" data-hide-in-language="python" aria-label="Java 及同源语言解题信息"><span class="mb"><span class="mb-k">Java 主方法</span><b>有序字典/双链表 + 单调时钟惰性过期 + 可重入锁</b></span><span class="mb"><span class="mb-k">时间</span><b>平均 O(1)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(capacity)</b></span></div>

<div class="meta-badges problem-meta" data-lang-scope="true" data-lang="python" aria-label="Python 解题信息"><span class="mb"><span class="mb-k">Python 主方法</span><b>双向链表 + 单调时钟惰性过期 + 互斥锁</b></span><span class="mb"><span class="mb-k">时间</span><b>平均 O(1)</b></span><span class="mb"><span class="mb-k">空间</span><b>O(capacity)</b></span></div>


## 题目与约束

字节跳动 2026 高频变体（LC 146 升级版）：设计并实现一个支持 **统一/自定义 TTL 过期时间** 且 **线程安全** 的 LRU 缓存，支持 `get(key)` 与 `put(key, value, ttl)`。

<section class="legacy-solution-panel java-solution-panel" data-hide-in-language="python" data-legacy-scope="true" markdown="1">

## Java 完整推导



### Java 核心不变量



> 每个条目绑定单调时钟过期时间，get 惰性淘汰过期键，put 满容时先清过期项再淘汰队头最久未用项。

## 完整推导

### 思路推导

1. **时间源选择**：必须使用单调时钟（Java `System.nanoTime()` / Python `time.monotonic()`），避免 NTP 校时或系统时钟回拨导致过期判定错乱。
2. **过期清理策略**：`get` 命中时检查 `now >= expireAt`，过期立即删除并返回 `-1`（惰性删除）；`put` 插入新键且达容量上限时，**先扫出已过期条目**，若仍满再淘汰队头最久未用键，避免把有效热键错误挤掉。
3. **并发安全**：用互斥锁保护复合读写（Java `ReentrantLock` / Python `threading.Lock`）；高并发追问可扩展为按 key 哈希分片的分段锁。

### Java 实现

```java
class TTLLRUCache {
    private static class Entry {
        int val;
        long expireNanos;
        Entry(int val, long expireNanos) {
            this.val = val;
            this.expireNanos = expireNanos;
        }
    }

    private final int capacity;
    private final long defaultTtlNanos;
    private final LinkedHashMap<Integer, Entry> map;
    private final ReentrantLock lock = new ReentrantLock();

    public TTLLRUCache(int capacity, long defaultTtlMillis) {
        this.capacity = capacity;
        this.defaultTtlNanos = defaultTtlMillis * 1_000_000L;
        this.map = new LinkedHashMap<>(capacity, 0.75f, true);
    }

    public int get(int key) {
        lock.lock();
        try {
            Entry e = map.get(key);
            if (e == null) return -1;
            if (System.nanoTime() >= e.expireNanos) {
                map.remove(key);
                return -1;
            }
            return e.val;
        } finally {
            lock.unlock();
        }
    }

    public void put(int key, int value, Long ttlMillis) {
        lock.lock();
        try {
            long now = System.nanoTime();
            long ttl = ttlMillis == null ? defaultTtlNanos : ttlMillis * 1_000_000L;
            if (map.containsKey(key)) {
                map.put(key, new Entry(value, now + ttl));
                return;
            }
            if (map.size() >= capacity) {
                map.entrySet().removeIf(en -> now >= en.getValue().expireNanos);
            }
            if (map.size() >= capacity) {
                Integer oldest = map.keySet().iterator().next();
                map.remove(oldest);
            }
            map.put(key, new Entry(value, now + ttl));
        } finally {
            lock.unlock();
        }
    }
}
```

### 复杂度

时间复杂度 `平均 O(1)`，空间复杂度 `O(capacity)`。核心不变量：每个条目绑定单调时钟过期时间，get 惰性淘汰过期键，put 满容时先清过期项再淘汰队头最久未用项。

### 易错点与扩展

- 不能用 `time.time()` / `System.currentTimeMillis()` 算过期，系统时间向后调整会导致缓存长期不过期。
- 满了先清过期项再淘汰 LRU 队头，防止已过期僵尸键占坑导致热数据被误删。

</section>

<section class="language-panel" data-lang-scope="true" data-lang="python" markdown="1">

## Python 完整推导

### 核心思路

1. **时间源选择**：必须使用单调时钟（Java `System.nanoTime()` / Python `time.monotonic()`），避免 NTP 校时或系统时钟回拨导致过期判定错乱。
2. **过期清理策略**：`get` 命中时检查 `now >= expireAt`，过期立即删除并返回 `-1`（惰性删除）；`put` 插入新键且达容量上限时，**先扫出已过期条目**，若仍满再淘汰队头最久未用键，避免把有效热键错误挤掉。
3. **并发安全**：用互斥锁 `ReentrantLock` / `threading.Lock` 保护复合读写；高并发追问可扩展为按 key 哈希分片的分段锁。

### Python 实现

> 参考来源：2026 Agent 真实面经高频手撕补全（Hot100 扩展）
>
> 基于 2026 真实面经高频手撕统计补充的 Java + Python 双语教学实现。

```python
import threading
import time


class Node:
    def __init__(self, key=0, value=0, expire=0.0):
        self.key = key
        self.value = value
        self.expire = expire
        self.prev = None
        self.next = None


class TTLLRUCache:
    def __init__(self, capacity: int, default_ttl: float = 60.0):
        self.capacity = capacity
        self.default_ttl = default_ttl
        self.nodes = {}
        self.dummy = Node()
        self.dummy.prev = self.dummy.next = self.dummy
        self.lock = threading.Lock()

    # 1. 从链表中移除节点
    def _remove(self, node: Node) -> None:
        node.prev.next = node.next
        node.next.prev = node.prev

    # 2. 插入链表头部（最近使用）
    def _push_front(self, node: Node) -> None:
        node.prev = self.dummy
        node.next = self.dummy.next
        node.prev.next = node
        node.next.prev = node

    # 3. 同时从哈希表和链表删除
    def _delete(self, node: Node) -> None:
        self._remove(node)
        del self.nodes[node.key]

    # 4. 清理所有已过期节点
    def _purge_expired(self, now: float) -> None:
        curr = self.dummy.prev
        while curr is not self.dummy:
            prev_node = curr.prev  # 先保存前驱，防止删除后断链
            if now >= curr.expire:
                self._delete(curr)
            curr = prev_node

    def get(self, key: int) -> int:
        with self.lock:
            node = self.nodes.get(key)
            if node is None:
                return -1
            if time.monotonic() >= node.expire:
                self._delete(node)
                return -1
            self._remove(node)
            self._push_front(node)
            return node.value

    def put(self, key: int, value: int, ttl: float = None) -> None:
        if self.capacity <= 0:
            return
        with self.lock:
            ttl = self.default_ttl if ttl is None else ttl
            node = self.nodes.get(key)

            # TTL 非正数，立即失效
            if ttl <= 0:
                if node is not None:
                    self._delete(node)
                return

            now = time.monotonic()
            expire = now + ttl

            # 已存在：更新值和过期时间，移到头部
            if node is not None:
                node.value = value
                node.expire = expire
                self._remove(node)
                self._push_front(node)
                return

            # 容量已满：先清过期，若仍满再删尾部
            if len(self.nodes) >= self.capacity:
                self._purge_expired(now)
            if len(self.nodes) >= self.capacity:
                self._delete(self.dummy.prev)

            # 插入新节点
            node = Node(key, value, expire)
            self.nodes[key] = node
            self._push_front(node)
```

本题围绕「双向链表 + 单调时钟惰性过期 + 互斥锁」展开，核心不变量为：每个条目绑定单调时钟过期时间，get 惰性淘汰过期键，put 满容时先清过期项再淘汰队头最久未用项。写出主循环后务必核对边界与异常输入。

### 复杂度

- 时间复杂度：`平均 O(1)`。
- 空间复杂度：`O(capacity)`。

时间复杂度 平均 O(1)，空间复杂度 O(capacity)；核心围绕「双向链表 + 单调时钟惰性过期 + 互斥锁」避免冗余扫描。

</section>

<!--bottom-nav-->
<div class="problem-nav">
<a class="problem-nav-btn" href="../18-AI算子与Agent手撕/9005-手写最小可用ReAct Agent Loop.html" target="_blank" rel="noopener noreferrer">← 上一题</a>
<a class="problem-nav-btn" href="../../../../index.html">🏠 回到 Hot 100 目录</a>
<a class="problem-nav-btn primary" href="../19-并发与工程手撕/9007-线程安全令牌桶限流器.html" target="_blank" rel="noopener noreferrer">下一题 →</a>
</div>
<!--/bottom-nav-->
