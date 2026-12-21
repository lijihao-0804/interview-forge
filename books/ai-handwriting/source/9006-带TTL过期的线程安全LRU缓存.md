<!-- {"difficulty": "中等", "method": "哈希表与双向链表 + 单调时钟 + 互斥锁", "time": "get 平均 O(1)，满容插入 O(C)", "space": "O(capacity)", "invariant": "满容插入新键时先清过期项，仍满才淘汰最久未使用项", "track": "dev", "priority": "P0", "category": "并发与服务", "legacy": "19-并发与工程手撕"} -->

### 题目与约束

实现线程安全的 LRU 缓存，每个键可以单独指定存活时间（TTL）。

- **输入**　容量 `C`、默认 TTL 和一系列 `put(key,value,ttl)`、`get(key)`。传 `null` 或 `None` 使用默认值。Java 用毫秒，Python 用秒。
- **输出**　写入无返回值。读取有效键返回其值，缺失或过期返回 `-1`。
- **约束**　容量非负，零容量不存储。键为整数，值为非负整数。TTL 有限且绝对值不超过一年，非正时立即删除该键。写入刷新期限，读取只更新访问顺序。到达截止时刻即过期。
- **样例**　容量 2，默认 10 秒。第 0 秒写入键值对 `(1,10)` 和 `(2,20)`，第二项 TTL 为 1 秒。第 1 秒写入 `(3,30)`，依次读取 `1,2,3` 得 `10,-1,30`。

### 思路推导

哈希表定位节点，双向链表记录访问顺序。Java 的 `LinkedHashMap` 开启访问排序，最旧项在开头。Python 用循环哨兵，最近访问的节点插到头部，尾部最旧。读命中也会改链表，因此检查、删除和移动都在同一把锁内完成。

用单调时钟计算期限。Java 通过时间差判断到期，避免直接比较纳秒时间戳跨越有符号边界时出错。自定义 TTL 使访问顺序与过期顺序无关。样例中较新的键 2 先过期，若直接淘汰最旧项会误删键 1。

### 复杂度与边界

哈希操作按平均情况计，读取、覆盖和未满插入通常用时 `O(1)`。满容量插入新键要扫描全部条目，即使没有过期项也需 `O(C)`，连续插入可能反复扫描。空间 `O(C)`。

### Java 实现

```java
import java.util.*;
import java.util.concurrent.locks.ReentrantLock;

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
            if (System.nanoTime() - e.expireNanos >= 0) {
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
            if (capacity == 0) return;
            if (ttl <= 0) {
                map.remove(key);
                return;
            }
            if (map.containsKey(key)) {
                map.put(key, new Entry(value, now + ttl));
                return;
            }
            if (map.size() >= capacity) {
                map.entrySet().removeIf(en -> now - en.getValue().expireNanos >= 0);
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

### Python 实现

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
    def __init__(self, capacity: int, default_ttl: float = 60.0, clock=time.monotonic):
        self.clock = clock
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
            if self.clock() >= node.expire:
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

            now = self.clock()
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


now = [0]
c = TTLLRUCache(2, 10, lambda: now[0])
c.put(1, 10)
c.put(2, 20, 1)
now[0] = 1
c.put(3, 30)
assert [c.get(k) for k in (1, 2, 3)] == [10, -1, 30]
c.get(1)
c.put(4, 40)
assert c.get(3) == -1
c.put(1, 99, 0)
assert c.get(1) == -1
```
