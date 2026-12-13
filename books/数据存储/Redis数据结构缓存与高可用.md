# Redis：数据结构、缓存与高可用

> 面向 AI Agent / Python 后端求职的 Redis 教材。以 AgentHub、Interview-Forge 两个项目为落地场景。
> 阅读顺序：新人按第 0~6 章顺序读；面试前回看第 1、2、3、5 章；冲刺直接做第 7 章自测。
> 版本口径：以 Redis 6/7 为准，标注 4.0、5.0、7.0 的关键差异。

## 怎么用这份笔记

- **数据结构打底**：第 1 章讲透五种类型和底层编码，后面所有方案（缓存、锁、限流、队列）都建在它上面。
- **面试四主线**：缓存三兄弟与一致性、分布式锁、持久化与高可用、消息队列，是最高频的四个区。
- **动手验证**：用 `redis-cli` 敲一遍 `SET NX EX`、Lua、`XREADGROUP`，比背命令可靠。
- **项目闭环**：每章的方案都要能落到 AgentHub 的 RAG 缓存、工具幂等、批量评测，以及 Interview-Forge 的在线判题上。

## 目录

- [0. 学习地图：Redis 面试考什么](#0-学习地图redis-面试考什么)
- [1. 基础认知与五种数据类型](#1-基础认知与五种数据类型)
- [2. 缓存机制与数据一致性](#2-缓存机制与数据一致性)
- [3. 原子操作、分布式锁与限流](#3-原子操作分布式锁与限流)
- [4. 消息队列与异步任务stream--pubsub--celery](#4-消息队列与异步任务stream--pubsub--celery)
- [5. 持久化、高可用与底层原理](#5-持久化高可用与底层原理)
- [6. AI Agent 项目实战与系统设计](#6-ai-agent-项目实战与系统设计)
- [7. 高频自测与面试题](#7-高频自测与面试题)

---

## 0. 学习地图：Redis 面试考什么

**一句话要点：Redis 面试考的是“为什么快、存什么、怎么保证一致、怎么控制并发、怎么异步、怎么高可用”这六件事，本质是把它当缓存层和运行时状态层来设计。**

### 0.1 高频考点与权重

| 主题 | 大厂高频考法 | 权重 |
|---|---|---|
| 数据结构 | 五类型选型、底层编码、跳表 | ★★★★ |
| 缓存 | 穿透/击穿/雪崩、Cache Aside、一致性 | ★★★★★ |
| 分布式锁 | `SET NX EX`、Lua 释放、看门狗、Redlock | ★★★★★ |
| 限流与幂等 | 四种算法、幂等键、原子扣减 | ★★★★ |
| 消息队列 | Stream 消费者组、ACK/PEL、Celery | ★★★★ |
| 持久化 | RDB/AOF/混合、恢复优先级 | ★★★★ |
| 高可用 | 主从、哨兵、Cluster 槽 | ★★★★ |
| 项目 | RAG 缓存、Agent 状态、批量评测 | ★★★★★ |

### 0.2 知识体系图

```mermaid
flowchart TD
    R["Redis"] --> A["数据结构与模型"]
    R --> B["缓存与一致性"]
    R --> C["并发控制"]
    R --> D["异步任务"]
    R --> E["可靠性与高可用"]
    A --> A1["五种类型 / 底层编码"]
    B --> B1["Cache Aside / 三兄弟"]
    C --> C1["原子操作 / 分布式锁 / 限流"]
    D --> D1["Stream / PubSub / Celery"]
    E --> E1["RDB/AOF / 主从哨兵集群"]
```

### 0.3 三条学习主线

1. **数据线**：Redis 是“跨进程共享的高速字典 + 多数据结构”，先把类型与编码立住。
2. **控制线**：单条命令原子，多条命令靠 Lua/事务串成原子，再往上堆分布式锁、限流、幂等。
3. **可靠性线**：异步任务用 Stream/Celery，数据不丢用 RDB/AOF，服务不断用主从/哨兵/集群。

### 0.4 本章速答

- 问：Redis 在 AI 后端里最核心的价值？答：提供跨实例共享的低延迟运行时数据层——缓存、状态、并发控制、任务队列四类职责。
- 问：面试怎么答才够深？答：先给结论，再给机制（怎么实现）、动机（为什么这样设计）、边界（失效场景与代价）。

## 1. 基础认知与五种数据类型

**一句话要点：Redis 快在“内存 + 单线程事件循环 + IO 多路复用 + 高效编码”，五种数据类型各自绑定一类业务形态，选型先看访问模式。**

### 1.1 为什么快：四条结论

- **纯内存操作**：常规命令不碰磁盘随机读，延迟在微秒级。
- **单线程执行命令**：主线程串行执行核心命令，免掉锁竞争和上下文切换，单条命令天然原子。
- **IO 多路复用**：一个线程用 epoll 监听大量 Socket，只处理就绪连接。
- **高效数据结构**：SDS、跳表、listpack、quicklist 针对场景定制。

单线程的代价：一条慢命令（`KEYS *`、大 key、海量 key 同时过期）会阻塞后续所有请求。对策是禁用 `KEYS`、拆分大 key、给 TTL 加随机偏移、用 `SLOWLOG` 监控。

### 1.2 单线程模型与一条命令的旅程

Redis 6.0 起网络 IO 可多线程（`io-threads`，默认 1），但命令执行、过期、淘汰仍由主线程；后台 BIO 线程负责 fsync、释放对象。

```mermaid
flowchart TD
    A["客户端请求到达 socket"] --> B["epoll 产生就绪事件"]
    B --> C["IO 线程读入缓冲区"]
    C --> D["主线程取出命令并执行"]
    D --> E["结果写入发送缓冲区"]
    E --> F["IO 线程写回 socket"]
```

### 1.3 五种数据类型对比

| 类型 | 底层编码（小/大） | 典型命令 | 典型场景 |
|---|---|---|---|
| String | int/embstr(≤44B) / raw | `SET GET INCR SETNX` | 缓存、计数、分布式锁 |
| Hash | listpack / 哈希表 | `HSET HGET HINCRBY` | 对象属性、任务状态 |
| List | quicklist | `LPUSH RPUSH LPOP BRPOP LTRIM` | 队列、短期记忆 |
| Set | intset / 哈希表 | `SADD SISMEMBER SINTER` | 去重、集合运算 |
| ZSet | listpack / 跳表+字典 | `ZADD ZRANGE ZINCRBY` | 排行榜、延迟队列、限流 |

```bash
SET user:1 '{"name":"张三"}' EX 3600     # 带过期的缓存
INCR page:view                            # 原子自增
HSET agent:run:001 status running         # 对象字段
LPUSH session:001:messages "hi"           # 短期记忆入队
SADD knowledge:processed doc_hash_001     # 文档去重
ZADD agent:ranking 95 "AgentA"            # 排行榜
```

扩展类型：**Bitmap**（位图，签到/活跃状态）、**HyperLogLog**（UV 近似统计，约 12KB）、**GEO**（经纬度，底层 ZSet）、**Stream**（消息流，第 4 章展开）。

### 1.4 底层编码对比

| 类型 | 小数据编码 | 大数据编码 | 切换动机 |
|---|---|---|---|
| String | int / embstr | raw | 长短与是否可整数化 |
| Hash | listpack | 哈希表 | 元素数/单值大小阈值 |
| List | quicklist(listpack 节点) | quicklist | 始终紧凑链表 |
| Set | intset（全整数） | 哈希表 | 出现非整数或超阈值 |
| ZSet | listpack | 跳表 + 字典 | 元素多时保障 O(log n) |

**ZSet 为什么用跳表**：插入删除 O(log n)、范围查询沿底层链表顺序扫描、实现比平衡树简单；配一个字典做 O(1) 的 score 查询。跳表节点维护 span（跨度），所以能按排名取元素。

### 1.5 TTL、Key 设计与陷阱

- Key 命名：`业务:资源:ID:属性`，例如 `agent:task:2001:status`、`rag:cache:kb001:v3:query_hash`；加环境前缀 `prod:` 隔离。
- `TTL` 返回：`≥0` 剩余秒数；`-1` 存在但无过期；`-2` 不存在。
- **陷阱**：对已有 TTL 的 key 再次 `SET` 会清掉过期时间，要保留用 `SET ... KEEPTTL`；而 `HSET`、`INCR` 等修改命令不会清除 TTL。
- 批量遍历用 `SCAN`（增量、可能重复），不用 `KEYS`（O(N) 阻塞）。

### 1.6 Python redis-py 与 FastAPI 集成

```python
import redis
r = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
r.set("name", "Alice", ex=60)
print(r.get("name"))
```

```python
from contextlib import asynccontextmanager
import redis.asyncio as redis
from fastapi import FastAPI, Request

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = redis.Redis(host="localhost", port=6379,
                                  decode_responses=True, max_connections=50)
    try:
        await app.state.redis.ping()
        yield
    finally:
        await app.state.redis.aclose()

app = FastAPI(lifespan=lifespan)

@app.get("/visit")
async def visit(request: Request):
    return {"count": await request.app.state.redis.incr("visit_count")}
```

`async def` 接口配异步客户端，避免同步网络 IO 阻塞事件循环；连接池复用 TCP 连接。

### 1.7 项目选型

| 项目功能 | 类型 | 原因 |
|---|---|---|
| RAG 检索缓存 / Embedding 缓存 | String | 完整结果序列化，一次读写 |
| Agent 运行进度 / 在线判题状态 | Hash | 高频更新独立字段 |
| Agent 短期记忆 | List | 按时间顺序保存、`LTRIM` 控窗口 |
| 知识库文档去重 | Set | `SADD` 原子判断是否已处理 |
| LLM Token 统计 | String | `INCRBY` 原子累加 |
| Agent 评测排行榜 | ZSet | 按分数排序 |

### 1.8 本章速答

- 问：Redis 为什么快？答：内存 + 单线程事件循环 + IO 多路复用 + 高效编码，瓶颈在网络 IO 而非 CPU。
- 问：String+JSON 与 Hash 怎么选？答：完整对象整体读写用 String；频繁改单个字段用 Hash。
- 问：`INCR` 原子而 `GET`+`SET` 不原子？答：`INCR` 是服务端一条命令，读改写不被插入；`GET`/`SET` 两条之间可被并发修改。

## 2. 缓存机制与数据一致性

**一句话要点：缓存是“空间换时间”，工程上要同时解决三件事——命中率（三兄弟治理）、与数据库的一致窗口、以及热点/大 key 的资源倾斜。**

### 2.1 缓存为什么有效与核心指标

缓存把访问成本高的数据（DB 查询、向量检索、Embedding 计算、LLM 推理、外部 API）放到低成本介质。核心指标：Cache Hit / Miss、Hit Rate、TTL、Eviction。

### 2.2 Cache Aside 读写流程

读：先查缓存，未命中查库并回填；写：先更新数据库，再删除缓存。删除而非更新，是因为删更简单，且避免并发下旧值覆盖新值。

```mermaid
flowchart TD
    A["读请求"] --> B["查缓存"]
    B -->|"命中"| C["返回缓存值"]
    B -->|"未命中"| D["查数据库"]
    D --> E["回填缓存(带 TTL)"]
    E --> F["返回结果"]
    G["写请求"] --> H["更新数据库"]
    H --> I["删除缓存"]
```

**为什么更新缓存会脏**：T1 写 DB=100 → T2 写 DB=200 → T2 写缓存=200 → T1 写缓存=100，最终缓存=100、DB=200。换成“删缓存”，读请求回填的一定是当时 DB 的最新值，最坏只是短暂缺失。

### 2.3 四种缓存模式

| 模式 | 机制 | 特点 |
|---|---|---|
| Cache Aside | 应用管缓存加载与失效 | 最常见、按需加载、控制灵活 |
| Read Through | 缓存层自动回源并写回 | 应用逻辑简单 |
| Write Through | 先写缓存再同步写 DB | 写延迟高，一致性好 |
| Write Back | 先写缓存、异步批量落库 | 吞吐高，宕机可能丢写 |

### 2.4 缓存穿透 / 击穿 / 雪崩

| 问题 | 现象 | 解决方案 |
|---|---|---|
| 穿透 | 查不存在的数据，缓存永不命中 | 参数校验、缓存空值（短 TTL）、布隆过滤器 |
| 击穿 | 单个热点 key 过期瞬间大量回源 | 互斥锁重建、逻辑过期、热点永不过期 |
| 雪崩 | 大量 key 同时失效或 Redis 挂 | TTL 随机抖动、多级缓存、高可用、限流降级 |

**布隆过滤器**：位数组 + k 个哈希函数，插入置 k 位为 1，查询全 1 才“可能存在”；有假阳性、无假阴性、不能删除。落地用 RedisBloom 的 `BF.ADD` / `BF.EXISTS`。

```mermaid
flowchart TD
    A["请求未命中缓存"] --> B{"数据在 DB 是否存在?"}
    B -->|"存在"| C["正常回填"]
    B -->|"不存在"| D{"是否已布隆/空值?"}
    D -->|"是"| E["直接拒绝"]
    D -->|"否"| F["空值缓存 + 布隆登记"]
    C --> G{"是否热点 key?"}
    G -->|"是"| H["互斥锁重建 / 逻辑过期"]
    G -->|"否"| I["普通回填 + TTL 抖动"]
```

### 2.5 缓存与数据库一致性

目标不是绝对强一致，而是**最终一致 + 可接受窗口**。

| 方案 | 一致性窗口 | 复杂度 | 适用 |
|---|---|---|---|
| 先更库再删缓存（Cache Aside） | 较小 | 低 | 通用首选 |
| 延迟双删 | 更小 | 中 | 并发写较多 |
| 订阅 binlog（Canal/CDC） | 很小 | 高 | 一致性要求高 |
| 分布式锁串行化 | 近强一致 | 高、性能差 | 极少数关键路径 |
| 直接读 DB 不缓存 | 强一致 | 低 | 金额等强一致场景 |

**延迟双删**：先删缓存 → 更新 DB → 延迟一段时间（一次读+回填的最坏耗时，通常几百毫秒到 1 秒）→ 再次删缓存。第二次删可能失败，要带重试或落 MQ 补偿；它缩小窗口，不等于强一致。

**写后删缓存为什么仍可能不一致**：① 并发读在更新前读到旧值、在删缓存后才回填；② DB 更新成功但删缓存失败。用 TTL 兜底、可靠失效事件、版本化 key 降低概率与持续时间。

### 2.6 热 Key 与大 Key

- **热 Key**：单 key 访问极高，打爆单节点 CPU/带宽。治理：本地缓存、请求合并、读流量拆分、多副本。
- **大 Key**：value 过大或元素过多，导致命令阻塞、网络传输压力、内存不均。治理：拆分、分页（`LRANGE`/`HSCAN`）、异步删除（`UNLINK`）。

### 2.7 AgentHub 的 RAG 多级缓存

一次 RAG 被拆成 Embedding → 检索 → Rerank → LLM 生成，每层都可缓存。

| 缓存层 | 内容 | 关键 Key 维度 |
|---|---|---|
| Embedding | 文本向量 | 模型版本 + 编码参数 + 文本 hash |
| Retrieval | 检索结果/文档 ID | 知识库 ID + 索引版本 + 权限范围 + 检索配置 + query hash |
| Rerank | 排序结果 | Reranker 版本 + query + 候选文档版本 |
| Response | 最终答案 | 模型版本 + 完整 prompt + 知识库版本 + 生成参数 |

```python
import hashlib, json

def make_cache_key(namespace, **params):
    raw = json.dumps(params, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"{namespace}:{digest}"

key = make_cache_key("rag:retrieval", tenant_id="t1", kb_id="kb1",
                     index_version=3, permission_scope="s1",
                     query="什么是Redis", top_k=10, method="hybrid")
```

知识库更新后按 `index_version` 提升版本号即可整体失效旧缓存，无需逐 key 删除。

### 2.8 本章速答

- 问：穿透/击穿/雪崩区别？答：查不存在 / 热点 key 过期瞬间 / 大量 key 同时失效。
- 问：为什么先更库再删缓存？答：避免并发下旧值覆盖新值，删比更新简单、按需回填。
- 问：RAG 缓存 Key 要带什么？答：所有影响结果的维度——模型版本、知识库版本、权限范围、检索参数、query。

## 3. 原子操作、分布式锁与限流

**一句话要点：Redis 单条命令原子，复合逻辑用 Lua 保证原子；分布式锁用 `SET NX EX` 加锁、Lua 释放、看门狗续期；限流靠计数/ZSet/令牌桶在 Lua 内原子完成。**

### 3.1 原子性的来源

Redis 单线程串行执行命令，单条命令执行期间不会被插入。`INCR`、`SETNX`、`HSET` 等天然原子。组合操作（读改写）必须靠事务、WATCH 或 Lua 拼成原子。

### 3.2 Pipeline / 事务 / WATCH / Lua

| 技术 | 作用 | 是否原子 |
|---|---|---|
| Pipeline | 批量发送命令，减少网络往返 | 否（只是打包） |
| MULTI/EXEC | 一组命令连续执行 | 顺序执行，不保证回滚 |
| WATCH | 乐观锁，提交时校验 key 是否被改 | 是（CAS） |
| Lua | 服务端原子执行复杂逻辑 | 是（整体原子，出错不回滚） |

Redis 事务不支持回滚：入队期语法错误整批不执行；执行期运行错误不撤销已执行命令。需要读改写原子时用 Lua。

### 3.3 分布式锁：加锁 / 续期 / 解锁

```mermaid
sequenceDiagram
    participant A as 客户端A
    participant R as Redis
    participant B as 客户端B
    A->>R: SET lock task001 NX EX 30
    R-->>A: OK 加锁成功
    B->>R: SET lock task001 NX EX 30
    R-->>B: nil 加锁失败
    A->>R: 业务执行中, 看门狗续期 PEXPIRE
    A->>R: Lua 比对 token 后 DEL
    R-->>A: 释放成功
```

```python
import uuid
UNLOCK = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
"""

def run_task():
    key, token = "lock:task:001", str(uuid.uuid4())
    if not r.set(key, token, nx=True, ex=30):
        return False
    try:
        execute_task()
        return True
    finally:
        r.eval(UNLOCK, 1, key, token)
```

要点：`NX` 保证互斥、`EX` 防死锁、value 用 UUID 保证“谁的锁谁释放”、解锁用 Lua 保证比对+删除原子。不要 `SETNX` 后再 `EXPIRE`（两条之间崩溃会死锁），也不要 `GET` 再 `DEL`（中间锁可能过期被抢）。

### 3.4 续期、Fencing Token 与 Redlock

- **看门狗**：后台每 ~10 秒把锁续到 30 秒，业务没结束锁不丢；进程挂了续期停，锁到期自动释放。Redisson 内置，Python 用 redis-py 锁 + 后台续期。
- **Fencing Token**：锁过期后旧持有者可能仍在写，用单调递增令牌，资源端只接受更大的令牌（如 `UPDATE ... WHERE fence < :new_fence`），从根上阻止过期写者。
- **Redlock**：向 N 个独立节点申请锁，多数成功才算拿到，缓解主从切换丢锁；正确性依赖时间/网络假设，严格场景配合数据库约束或协调服务。

### 3.5 限流：固定窗口 / 滑动窗口 / 令牌桶

```mermaid
flowchart TD
    A["请求到达"] --> B{"选哪种算法"}
    B -->|"固定窗口"| C["INCR 当前窗口计数, 超限拒绝"]
    B -->|"滑动窗口"| D["ZSet 记录时间戳, 清窗口外, 计数判断"]
    B -->|"令牌桶"| E["按速率补令牌, 桶内有令牌才放行"]
    C --> F["放行或拒绝"]
    D --> F
    E --> F
```

| 算法 | 思想 | 特点 |
|---|---|---|
| 固定窗口 | 固定时间段计数 | 简单，有窗口边界突发 |
| 滑动窗口 | 统计最近一段请求 | 精确，ZSet 存储成本 |
| 漏桶 | 固定速率输出 | 平滑流量 |
| 令牌桶 | 固定速率补令牌 | 允许一定突发 |

```lua
-- 固定窗口限流：每用户每秒最多 N 次，原子完成
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("PEXPIRE", KEYS[1], ARGV[1])
end
if current > tonumber(ARGV[2]) then
    return 0
end
return 1
```

`INCR` 与 `PEXPIRE` 分开写会在崩溃时留下永不过期的 key，用 Lua 一次完成。

### 3.6 幂等控制

幂等关注“同一逻辑操作重复执行是否产生额外副作用”。实现三步：

```python
# 1) 稳定幂等键：用户 + 业务 + 请求指纹
idem_key = f"idem:{user_id}:{tool_call_id}"
# 2) SET NX 原子登记，重复请求直接拦下
if not r.set(idem_key, "processing", nx=True, ex=3600):
    return get_existing_result(idem_key)
try:
    result = do_side_effect_tool()
    r.set(idem_key, json.dumps({"status": "done", "result": result}), ex=3600)
    return result
except Exception:
    r.delete(idem_key)   # 失败释放，允许安全重试
    raise
```

外部副作用操作还要配合下游幂等接口、数据库唯一约束和结果核验，避免“超时但实际已执行”的重复。

### 3.7 本章速答

- 问：为什么释放锁用 Lua？答：比对 token 与删除必须原子，否则可能误删别人的锁。
- 问：锁过期业务没跑完？答：看门狗续期；进程挂了续期停；严格场景加 Fencing Token。
- 问：限流怎么原子？答：计数/判断/写回放进 Lua，避免并发同时通过。

## 4. 消息队列与异步任务（Stream / PubSub / Celery）

**一句话要点：List 只能做简单排队，Pub/Sub 即发即弃只适合通知，可靠任务用 Stream 消费者组 + ACK + PEL + XAUTOCLAIM，工程落地用 Celery。**

### 4.1 为什么需要异步

耗时任务（批量评测、在线判题、知识库文档处理、LLM 长调用）若同步执行，会占满请求线程、拉高延迟、难以重试。异步化把“接收请求”和“执行任务”解耦，实现削峰、重试、水平扩容。

### 4.2 List / PubSub / Stream 对比

| 维度 | List | Pub/Sub | Stream |
|---|---|---|---|
| 结构 | 列表 | 频道广播 | 追加式消息日志 |
| 保存消息 | 是 | 否 | 是 |
| 历史回放 | 有限 | 不支持 | 支持 |
| 消费者组 | 自行实现 | 不支持 | 支持 |
| ACK | 自行实现 | 不支持 | 支持 |
| 失败恢复 | 自行实现 | 不支持 | 支持重新领取 |
| 场景 | 简单队列 | 实时通知 | 可靠任务与事件 |

### 4.3 Stream 消费者组、ACK 与 PEL

```mermaid
sequenceDiagram
    participant P as 生产者 FastAPI
    participant S as Stream eval:tasks
    participant W1 as Worker A
    participant W2 as Worker B
    P->>S: XADD 任务001
    W1->>S: XREADGROUP 领取任务001
    Note over S: 记入 PEL, 归属 Worker A
    W1->>W1: 执行任务
    W1->>S: XACK 任务001
    Note over W1: 若宕机未 ACK
    W2->>S: XAUTOCLAIM 空闲超60s
    S-->>W2: 转移任务001给 Worker B
    W2->>S: XACK 任务001
```

- **消费者组**：同组一条新消息通常只分给一个消费者，实现任务分担；不同组各自独立消费（统计组、审计组）。
- **PEL（待确认列表）**：记录已分配未 ACK 的消息，含归属消费者、投递次数。
- **ACK**：任务结果持久化后再 `XACK`，只删 PEL 记录，不删原始消息。

### 4.4 生产与消费代码

```python
# 生产
msg_id = r.xadd("eval:tasks", {"task_id": "001", "type": "evaluation"})

# 建组（$ 表示只消费建组之后的新消息，0 表示从头消费历史）
r.xgroup_create(name="eval:tasks", groupname="eval_workers", id="0", mkstream=True)

# 消费
messages = r.xreadgroup("eval_workers", "worker_01",
                        {"eval:tasks": ">"}, count=1, block=5000)
for _, entries in messages:
    for message_id, data in entries:
        execute_task(data["task_id"])
        r.xack("eval:tasks", "eval_workers", message_id)

# Worker 宕机后领取空闲超过 60 秒的消息
r.xautoclaim(name="eval:tasks", groupname="eval_workers",
             consumername="worker_02", min_idle_time=60000,
             start_id="0-0", count=10)
```

### 4.5 三种投递语义

| 语义 | 会丢 | 会重复 | 实现 |
|---|---|---|---|
| At-most-once | 可能 | 一般不 | Pub/Sub |
| At-least-once | 一般不 | 可能 | Stream + ACK + 重投 |
| Exactly-once | 目标否 | 目标否 | 至少一次 + 消费者幂等 + 唯一约束 |

工程主流：**至少一次投递 + 消费者幂等**，实现业务效果上的恰好一次。

### 4.6 Celery + Redis

Celery 建在 Broker 之上的任务框架，Redis 可同时当 Broker 和 Result Backend（走 Kombu transport，不是直接用 Stream）。

```python
from celery import Celery

app = Celery("agent_tasks",
             broker="redis://localhost:6379/0",
             backend="redis://localhost:6379/1")

@app.task(autoretry_for=(TimeoutError,), retry_backoff=True,
          retry_jitter=True, retry_kwargs={"max_retries": 3},
          acks_late=True, reject_on_worker_lost=True)
def evaluate_agent(task_id):
    return run_evaluation(task_id)
```

`acks_late=True` 让任务完成后才确认消息，配合幂等处理 Worker 异常退出的重投。Redis Broker 的 `visibility_timeout` 要大于最长任务时长，否则任务还在跑就被再次投递。

| 对比 | BackgroundTasks | Celery |
|---|---|---|
| 中间件 | 不需要 | 需要 |
| 执行位置 | 当前进程 | 独立 Worker |
| 跨机/扩容 | 否 | 是 |
| 重试/状态 | 自行实现 | 内置 |

轻量短任务用 BackgroundTasks；批量评测、文档解析、在线判题用 Celery。

### 4.7 项目异步任务架构

```mermaid
flowchart TD
    U["用户提交任务"] --> A["FastAPI 服务"]
    A --> D["数据库: 建任务记录 + Outbox"]
    A --> Q["Redis Stream 任务队列"]
    Q --> W["Worker 原子领取"]
    W --> E1["Agent 批量评测"]
    W --> E2["在线代码判题(沙箱)"]
    W --> E3["知识库文档处理"]
    E1 --> P["结果持久化 PostgreSQL"]
    E2 --> P
    E3 --> P
    P --> ACK["XACK 确认消息"]
    P --> S["Redis 更新实时进度"]
    S --> V["用户查询任务状态"]
```

### 4.8 本章速答

- 问：Stream 和 Pub/Sub 区别？答：Pub/Sub 即发即弃不持久；Stream 持久、有消费者组和 ACK。
- 问：Worker 宕机任务怎么恢复？答：`XPENDING` 查未确认，`XAUTOCLAIM` 领取空闲超时消息重投。
- 问：怎么防重复消费？答：消息带稳定业务 ID + 幂等键/唯一约束，至少一次投递即可。

## 5. 持久化、高可用与底层原理

**一句话要点：持久化回答“重启怎么恢复数据”，主从回答“怎么有副本”，哨兵回答“故障怎么自动切换”，Cluster 回答“容量和写怎么水平扩展”。**

### 5.1 RDB / AOF / 混合持久化

| 对比 | RDB | AOF |
|---|---|---|
| 核心思想 | 数据快照 | 写命令日志 |
| 丢数据风险 | 丢一个快照周期 | everysec 一般丢约 1 秒 |
| 文件大小 | 小 | 大（可重写） |
| 恢复速度 | 快 | 慢（混合后接近 RDB） |
| 触发 | `BGSAVE`/save 规则 | 每写命令追加，可重写 |
| 用途 | 备份、冷备 | 生产主持久化 |

- **RDB**：`fork()` 子进程写快照，父进程继续服务；COW 让子进程看到快照开始时的数据，只有写时才复制内存页。开销来自 fork 阻塞、COW 额外内存、磁盘 IO。
- **AOF 刷盘**：`always`（每命令 fsync，最安全最慢）、`everysec`（每秒，推荐）、`no`（交给 OS）。
- **AOF 重写**：按当前内存生成最小命令集（100 万次 `INCR` 压成一条 `SET`）。7.0 起多部件：BASE(RDB) + INCR + manifest，重写期间照常处理请求。
- **混合持久化**：`aof-use-rdb-preamble yes`，AOF 文件 = RDB 头 + 增量命令；同时存在时**优先用 AOF 恢复**（数据更全）。

### 5.2 主从 / 哨兵 / Cluster

- **主从复制**：master 写、slave 读。首次全量（`PSYNC` → RDB + 缓冲区命令），之后增量（replid + offset + backlog 补发）。复制是**异步**的，master 宕机前未传到的写会丢，这就是切换丢锁的根源。
- **Sentinel**：监控、通知、自动故障转移。单哨兵主观下线（SDOWN）→ 满足 quorum 客观下线（ODOWN）→ 多数派选 Leader → 选 slave 提升（优先级 → 复制偏移量 → runid）。脑裂用 `min-replicas-to-write` 缓解。
- **Cluster**：16384 槽，`CRC16(key) % 16384` 定槽。`MOVED`（槽已迁，更新路由）、`ASK`（迁移中临时转向，需先发 `ASKING`）。hash tag `{run001}` 把多 key 放同槽，是多 key Lua 的前提。最少 3 主。

### 5.3 单机 / 主从 / 哨兵 / 集群对比

| 维度 | 单机 | 主从 | Sentinel | Cluster |
|---|---|---|---|---|
| 数据副本 | 否 | 是 | 是 | 是 |
| 读写分离 | 否 | 是 | 是 | 副本读 |
| 自动故障转移 | 否 | 否 | 是 | 是 |
| 数据分片 | 否 | 否 | 否 | 是 |
| 写入水平扩展 | 否 | 否 | 否 | 是 |
| 适用 | 小型 | 读多写少 | 高可用 | 大规模 |

### 5.4 架构演进与数据流

```mermaid
flowchart TD
    A["单机 Redis"] --> B["主从复制: 增加数据副本"]
    B --> C["Sentinel: 增加自动故障转移"]
    A --> D["RDB/AOF: 重启恢复数据"]
    C --> E["Cluster: 切片 + 复制 + 故障转移"]
    F["内存数据"] --> G["RDB 快照"]
    F --> H["AOF 写日志"]
    G --> I["重启恢复"]
    H --> I
```

### 5.5 底层数据结构

| 结构 | 用途 | 关键点 |
|---|---|---|
| SDS | 动态字符串 | O(1) 取长度、二进制安全、预分配 |
| 哈希表 | Hash/Set 大编码 | 渐进式 rehash，新旧表并存 |
| listpack | Hash/ZSet 小编码 | 紧凑、避免 ziplist 连锁更新 |
| quicklist | List | listpack 节点组成的双向链表 |
| 跳表 | ZSet 有序 | O(log n)、span 支持排名 |

### 5.6 内存与性能排查

| 命令 | 作用 |
|---|---|
| `SLOWLOG GET 10` | 最近慢命令（服务端执行时间） |
| `INFO memory` | used_memory / rss / 碎片率 |
| `INFO stats` | 命中、淘汰、请求统计 |
| `CLIENT LIST` | 连接明细（连接池是否耗尽） |
| `redis-cli --bigkeys/--hotkeys` | 找大 key / 热 key |

内存碎片看 `used_memory_rss / used_memory` 比值，过高时减少大对象频繁增删、考虑 active defrag 或实例迁移。

### 5.7 本章速答

- 问：RDB/AOF 区别？答：快照恢复快丢一个周期；日志丢得少文件大；4.0 起可混合。
- 问：主从/哨兵/集群？答：副本 / 自动故障转移 / 数据分片扩展。
- 问：Cluster 为什么用 16384 槽？答：Key→槽→节点两层映射，扩容只迁槽，槽位信息约 2KB 位图。

## 6. AI Agent 项目实战与系统设计

**一句话要点：把 Redis 当 Agent 系统的“缓存层 + 状态层 + 控制层 + 调度层”，核心业务事实仍由 PostgreSQL 承载。**

### 6.1 AgentHub 整体架构

```mermaid
flowchart TD
    U["用户/前端"] --> F["FastAPI 后端"]
    F --> AE["Agent Engine"]
    F --> RE["RAG Engine"]
    F --> TS["Task Scheduler"]
    AE --> R["Redis"]
    RE --> R
    TS --> R
    AE --> P[("PostgreSQL 业务事实")]
    RE --> Q[("Qdrant 向量库")]
    AE --> L["LLM API"]
    R --> R1["缓存 / 限流 / 状态 / 队列 / 并发控制"]
```

Redis 承担五类职责：缓存（String/Hash/TTL）、状态（Hash/List）、控制（Lua/分布式锁）、调度（Stream/Celery）、通信（Pub/Sub）。

### 6.2 RAG 缓存设计要点

- 分层缓存 Embedding、Retrieval、Rerank、Response，逐层减少重复计算。
- Key 纳入所有影响结果的维度（模型版本、知识库版本、权限范围、检索参数、query），用 `make_cache_key` 统一生成。
- 一致性用版本化（`index_version`）+ 主动失效 + TTL。知识库更新提升版本号即整体失效。
- 并发控制用请求合并、互斥锁、TTL 随机抖动，防热点失效回源风暴。
- 用命中率、P95 延迟、模型调用次数、Token 消耗、Recall/nDCG 评估收益。

### 6.3 会话与记忆管理

| 记忆类型 | 存储 | 原因 |
|---|---|---|
| 工作记忆 | 进程内存 / Redis | 高频、生命周期短 |
| 短期记忆 | Redis List / Hash | 按时间读、快速更新 |
| 长期记忆 | PostgreSQL | 持久化、结构化管理 |
| 语义记忆 | 向量库 | 相似度检索 |
| 完整对话历史 | PostgreSQL | 分页、审计、恢复 |

```python
def add_message(session_id, role, content):
    key = f"session:{session_id}:messages"
    msg = json.dumps({"role": role, "content": content}, ensure_ascii=False)
    with r.pipeline() as pipe:
        pipe.rpush(key, msg)
        pipe.ltrim(key, -20, -1)   # 只留最近 20 条
        pipe.expire(key, 3600)
        pipe.execute()
```

Redis 负责“存记忆”，上下文管理器负责“选哪些记忆进模型”（Token 预算、截断、摘要、相关检索），二者分离。

### 6.4 工具调用幂等与执行状态

Agent 会操作真实业务系统，必须把“是否允许执行 / 是否正在执行 / 是否已执行 / 是否真正成功”分开管理。

```python
# 运行状态用 Hash 承载实时进度
key = "agent:run:001"
r.hset(key, mapping={"status": "running", "current_step": 0,
                     "tool_calls": 0, "token_usage": 0})
r.expire(key, 7200)

with r.pipeline() as pipe:
    pipe.hincrby(key, "current_step", 1)
    pipe.hincrby(key, "tool_calls", 1)
    pipe.hincrby(key, "token_usage", 1500)
    pipe.execute()
```

控制链：Pydantic 校验 → 策略校验 → 幂等键检查 → 原子领取执行资格（`SET NX` + 租约）→ 执行工具 → 核验结果 → 持久化证据 → 更新 Redis 状态。协作式取消靠 `agent:run:001:cancel` 标记，Worker 每步检查后停止。

### 6.5 LLM 网关多维限流与配额

| 维度 | Redis 实现 |
|---|---|
| 用户/租户 RPM | String + Lua 固定窗口 |
| 模型 RPM/TPM | 固定/滑动窗口，按模型独立 key |
| 最大并发 | 带租约的分布式信号量 |
| 每日 Token 配额 | 原子计数 + 持久化统计 |
| 预算扣减 | Lua 原子预留 + 事后结算 |

**配额预留原子化**：三个请求同时读到剩余 10000 Token，若各自判断再扣减会超卖；必须在 Lua 内“判断+扣减”一次完成，剩余不足直接拒绝或排队。模型返回真实用量后结算。

### 6.6 批量评测与在线判题异步架构

- 接口层：FastAPI 接收请求，数据库事务建任务 + 写 Outbox，保证“建了任务就一定会发消息”。
- 调度层：Stream/Celery 管队列，限流 + 并发控制 + 优先级。
- 执行层：独立 Worker 原子领取、沙箱判题/评测，维护租约、支持重试与恢复。
- 持久化层：结果落 PostgreSQL，事务提交后 `XACK`，Redis 更新实时进度，Pub/Sub 推送前端。

### 6.7 数据边界

| 数据 | 存储 | 理由 |
|---|---|---|
| 评测最终结果、工具执行证据、审批记录 | PostgreSQL | 权威、可审计 |
| 任务实时进度、临时缓存、请求计数 | Redis | 可重建的运行时数据 |
| 知识库向量 | 向量数据库 | 相似度检索 |

Redis 里的 `status=success` 只是运行时状态，不能替代真实业务结果和核验证据。

### 6.8 本章速答

- 问：AgentHub 怎么用 Redis？答：缓存（RAG/Embedding）、状态（会话/进度）、控制（限流/锁/幂等）、调度（Stream/Celery）四层。
- 问：怎么防工具重复执行？答：稳定幂等键 + `SET NX` 原子登记 + 执行租约/Fencing + 结果核验。
- 问：哪些数据不能只放 Redis？答：评测结果、执行证据、审批记录等权威业务数据，必须落 PostgreSQL。

## 7. 高频自测与面试题

**一句话要点：先盖住右列自答，能答八成再往下；追问型题要能说出机制、动机与边界三层。**

### 7.1 分主题自测

| 主题 | 问题 | 一句话要点 |
|---|---|---|
| 基础 | Redis 为什么快 | 内存 + 单线程 + IO 多路复用 + 高效编码 |
| 基础 | 五种类型场景 | String 缓存计数、Hash 对象、List 队列、Set 去重、ZSet 排行 |
| 基础 | 单线程缺点 | 慢命令阻塞全部请求 |
| 编码 | ZSet 底层 | 跳表 + 字典，span 支持排名 |
| 缓存 | 穿透/击穿/雪崩 | 查不存在 / 热点过期 / 大量同失效 |
| 缓存 | 一致性写入 | 先更库再删缓存，延迟双删/Canal 缩窗口 |
| 缓存 | 过期删除 vs 淘汰 | TTL 到点清理 vs 内存满逐出 |
| 锁 | 加锁/释放 | `SET NX EX` 原子加，Lua 原子释放 |
| 锁 | 看门狗 | 后台续期，进程挂则到期释放 |
| 锁 | 主从丢锁 | 异步复制导致，Redlock 缓解但有争议 |
| 限流 | 四算法 | 固定/滑动窗口、漏桶、令牌桶 |
| 幂等 | 实现 | 幂等键 + `SET NX`/唯一约束 + 状态管理 |
| 队列 | Stream vs Pub/Sub | 持久+ACK vs 即发即弃 |
| 队列 | 失败恢复 | `XPENDING` 查，`XAUTOCLAIM` 领取 |
| 持久化 | RDB vs AOF | 快照快、日志丢得少 |
| 持久化 | 恢复优先级 | AOF 优先 |
| 高可用 | 主从/哨兵/集群 | 副本 / 故障转移 / 分片扩展 |
| 集群 | 16384 槽 | CRC16 取模，两层映射，扩容迁槽 |

### 7.2 追问型自测（只给提示）

1. 为什么 `GET`+`SET` 不原子而 `INCR` 原子？（提示：单条命令串行 vs 两条之间可被插入）
2. 缓存“先更库再删缓存”为什么仍可能不一致？（提示：并发读回填旧值、删缓存失败；TTL/CDC/版本化兜底）
3. 延迟双删的延迟取多少？（提示：一次读+回填的最坏耗时，几百毫秒到 1 秒；第二次删要重试补偿）
4. 分布式锁为什么需要 UUID 和 Fencing Token 两样？（提示：UUID 验身份防误删，Fencing 防过期写者继续写）
5. Stream 的 ACK 和“删消息”是一回事吗？（提示：`XACK` 只删 PEL 记录，消息仍在 Stream，其他组仍可读）
6. AOF 重写期间为什么还能处理请求？（提示：fork 子进程生成 BASE，父进程写 INCR，manifest 收尾）

### 7.3 易混淆概念

| 概念 A | 概念 B | 核心区别 |
|---|---|---|
| 原子性 | 幂等性 | 操作过程不可分割 vs 重复执行无额外效果 |
| 分布式锁 | 幂等性 | 并发互斥 vs 重复业务控制 |
| UUID | Fencing Token | 身份验证 vs 执行时序防旧写 |
| TTL | 内存淘汰 | 时间触发 vs 容量触发 |
| 穿透 | 击穿 | 数据不存在 vs 热点失效 |
| 击穿 | 雪崩 | 局部热点 vs 大面积失效 |
| LRU | LFU | 最近访问时间 vs 访问频率 |
| 热 Key | 大 Key | 访问频率 vs 数据规模 |
| 限流 | 并发限制 | 进入速率 vs 同时运行数 |
| 熔断 | 降级 | 故障隔离 vs 替代服务 |
| Pub/Sub | Stream | 实时广播 vs 可恢复消息处理 |
| 持久化 | 高可用 | 数据恢复 vs 服务连续性 |
| 主从复制 | 数据分片 | 数据冗余 vs 容量扩展 |
| Sentinel | Cluster | 故障转移 vs 分布式扩展 |

### 7.4 考前 30 分钟速记

- **为什么快**：内存 + 单线程事件循环 + epoll + 高效数据结构；6.0 多线程只处理网络 IO。
- **三兄弟**：穿透查不存在（空值/布隆）、击穿热点过期（互斥锁/逻辑过期）、雪崩大量同失效（随机 TTL/多级缓存/高可用）。
- **一致性**：先更库再删缓存，延迟双删/Canal 缩窗口，强一致别缓存。
- **分布式锁**：`SET NX EX` 原子拿、Lua 原子释放、看门狗续期、value 用 UUID。
- **限流**：固定/滑动窗口、漏桶、令牌桶，判断与计数放进 Lua。
- **队列**：Stream 消费者组 + ACK + PEL + `XAUTOCLAIM`，Celery 做工程落地。
- **持久化/高可用**：RDB 快照 + AOF 日志可混合；主从复制、哨兵转移、Cluster 16384 槽。
- **项目**：Redis 当缓存/状态/控制/调度四层，权威业务数据落 PostgreSQL。
