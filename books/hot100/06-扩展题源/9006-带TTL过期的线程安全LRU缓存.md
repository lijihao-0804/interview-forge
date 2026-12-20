### 题目与约束

字节跳动 2026 高频变体（LC 146 升级版）：设计并实现一个支持 **统一/自定义 TTL 过期时间** 且 **线程安全** 的 LRU 缓存，支持 `get(key)` 与 `put(key, value, ttl)`。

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
