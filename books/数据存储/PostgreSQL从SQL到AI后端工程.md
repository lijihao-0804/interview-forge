# PostgreSQL：从 SQL 到 AI 后端工程

> 目标读者：准备 AI Agent 开发、Python 后端与算法岗的候选人，需要一个既能支撑 AgentHub、Interview-Forge 项目落地、又能覆盖面试八股的数据库主线。
> 阅读方式：首次学习按第 0~10 章顺序读；面试前重点回看第 3、4、6、7、9 章；冲刺阶段直接做第 10 章的综合题与 SQL 手写题。
> 版本口径：以 PostgreSQL 15/16 的经典堆表与 MVCC 实现为准，涉及 MySQL 的对比以 InnoDB 8.0 为参照；不追具体小版本才有的特性。

## 怎么用这份笔记

- **以 PostgreSQL 为主线，MySQL 做对照**：两者在 SQL、索引、事务、锁、MVCC 上大量共通，差异集中在存储组织、MVCC 实现与默认隔离级别，抓差异即可，不必重学一遍。
- **机制串成一条链**：索引原理 → 执行计划 → 事务隔离 → MVCC/锁 → WAL/VACUUM，每一环都能用项目里的 SQL 验证。
- **项目驱动**：每章用 AgentHub（评测、任务领取、执行证据）与 Interview-Forge（判题提交、幂等登记）的真实场景举例，让八股有落脚点。
- **动手验证**：在本地起一个 PostgreSQL，建表插数据，用 `EXPLAIN (ANALYZE, BUFFERS)` 观察索引选择和真实耗时，比背诵结论可靠。

## 目录

- [0. 学习地图：PostgreSQL 面试考什么](#0-学习地图postgresql-面试考什么)
- [1. 基础与 SQL](#1-基础与-sql)
- [2. 表设计与数据建模](#2-表设计与数据建模)
- [3. 索引原理与结构](#3-索引原理与结构)
- [4. 查询优化与执行计划](#4-查询优化与执行计划)
- [5. 事务与 ACID](#5-事务与-acid)
- [6. 隔离级别与 MVCC](#6-隔离级别与-mvcc)
- [7. 锁机制与并发控制](#7-锁机制与并发控制)
- [8. 存储、WAL 日志与高可用](#8-存储wal-日志与高可用)
- [9. Python、SQLAlchemy 与 FastAPI 数据库开发](#9-pythonsqlalchemy-与-fastapi-数据库开发)
- [10. AI Agent 项目实战与高频面试题](#10-ai-agent-项目实战与高频面试题)

---

## 0. 学习地图：PostgreSQL 面试考什么

**一句话要点**：PostgreSQL 面试的主线是「索引 → 执行计划 → 事务隔离 → MVCC/锁 → WAL/持久化」，再叠加 Agent 项目的建模、幂等与任务调度；把这条链讲顺就是高分答案。

### 0.1 高频考点与权重

| 主题 | 大厂高频考点 | 面试权重 |
|---|---|---|
| SQL 与建模 | JOIN、窗口函数、CTE、JSONB、约束 | ★★★★ |
| 索引 | B+ 树、堆表 TID、联合索引最左前缀、覆盖索引 | ★★★★★ |
| 优化 | EXPLAIN、扫描方式、JOIN 算法、深分页 | ★★★★★ |
| 事务 | ACID、隔离级别、并发异常 | ★★★★★ |
| MVCC | xmin/xmax、快照、ReadView、VACUUM | ★★★★★ |
| 锁 | 行锁、表锁、死锁、`FOR UPDATE SKIP LOCKED` | ★★★★★ |
| 存储与日志 | Shared Buffers、WAL、Checkpoint、流复制 | ★★★★ |
| 工程 | SQLAlchemy、连接池、Alembic、N+1 | ★★★★ |
| Agent 实战 | 评测表、任务领取、Outbox、RLS、pgvector | ★★★★ |

### 0.2 知识体系总览

```mermaid
flowchart TD
    R["PostgreSQL 从 SQL 到 AI 后端"]
    R --> C0["0 学习地图"]
    C0 --> C1["1 基础与 SQL"]
    C1 --> C2["2 表设计与建模"]
    C2 --> C3["3 索引原理"]
    C3 --> C3a["B+ 树 / 联合索引 / 覆盖索引"]
    C3a --> C4["4 查询优化"]
    C4 --> C5["5 事务与 ACID"]
    C5 --> C6["6 隔离级别与 MVCC"]
    C6 --> C6a["xmin / xmax / 快照 / ReadView"]
    C6a --> C7["7 锁与并发控制"]
    C7 --> C7a["行锁 / 间隙锁 / SKIP LOCKED"]
    C7a --> C8["8 存储 WAL 与高可用"]
    C8 --> C9["9 Python 与 SQLAlchemy"]
    C9 --> C10["10 AI Agent 实战"]
    C10 --> C10a["评测 / 幂等 / Outbox / RLS / pgvector"]
```

### 0.3 学习方法

1. **先跑通一条 SQL 的生命周期**：解析 → 规划 → 执行 → 存储读写，后面所有概念都能挂到这条链上。
2. **每个结论配一次 EXPLAIN**：索引失效、回表、覆盖索引，都能用执行计划证伪或证实。
3. **用差异记忆 MySQL**：默认隔离级别（PG 是 RC、MySQL 是 RR）、MVCC 存储位置（堆表旧元组 vs Undo Log）、历史清理（VACUUM vs Purge）三处差异记牢，其余按共通理解。

### 高频问法

- **问：为什么不分别学 PostgreSQL 和 MySQL？** 答：二者在 SQL、索引、事务、并发控制上共享同一套关系模型与 B+ 树思想，差异集中在存储组织、MVCC 实现和默认隔离级别，抓三点差异即可迁移。
- **问：PostgreSQL 相比 MySQL 的核心优势？** 答：堆表 + 丰富索引类型（GIN/GiST/BRIN）、JSONB、RLS、扩展生态（pgvector）、`FOR UPDATE SKIP LOCKED` 成熟，适合复杂查询与多租户 SaaS / Agent 平台。

---

## 1. 基础与 SQL

**一句话要点**：SQL 是声明式语言，先理解逻辑执行顺序，再掌握 JOIN、聚合、窗口函数与 PostgreSQL 的 `RETURNING`/`ON CONFLICT` 特色语法，就能覆盖 90% 的业务查询。

### 1.1 数据类型选型

| 类型 | 适用场景 | 注意点 |
|---|---|---|
| `BIGINT` / `INTEGER` | ID、计数、外键 | 用 `GENERATED ... AS IDENTITY` 做自增 |
| `UUID` | 分布式主键、对外暴露 ID | 无序插入会加剧 B-tree 页分裂，注意顺序 |
| `TEXT` / `VARCHAR(n)` | 文本 | PG 中 `TEXT` 与 `VARCHAR` 性能基本一致，长度约束只是业务校验 |
| `NUMERIC` | 金额、精确小数 | 精确但比浮点慢；`REAL/DOUBLE` 会丢精度 |
| `TIMESTAMPTZ` | 时间戳 | 存 UTC、按会话时区显示，业务时间统一用它 |
| `JSONB` | 动态结构、配置快照 | 可索引、可包含查询；写入有解析成本 |
| `BOOLEAN` | 状态位 | 避免用 `0/1` 混淆语义 |

### 1.2 SQL 逻辑执行顺序

物理执行由优化器决定，但逻辑顺序固定，写错 `WHERE` 与 `HAVING` 多半源于没记住这张图。

```mermaid
flowchart TD
    A["FROM 与 JOIN 组装数据"] --> B["WHERE 过滤行"]
    B --> C["GROUP BY 分组"]
    C --> D["HAVING 过滤分组"]
    D --> E["窗口函数计算"]
    E --> F["SELECT 投影列"]
    F --> G["DISTINCT 去重"]
    G --> H["ORDER BY 排序"]
    H --> I["LIMIT 与 OFFSET 截断"]
```

要点：`WHERE` 在分组前过滤行，`HAVING` 在分组后过滤组；`SELECT` 里定义的别名不能在 `WHERE` 中引用，但可在 `ORDER BY` 中引用。

### 1.3 多表查询与 JOIN

| JOIN | 语义 | 场景 |
|---|---|---|
| `INNER JOIN` | 只保留两表都匹配的行 | 取交集，如「有运行记录的 Agent」 |
| `LEFT JOIN` | 保留左表全部行 | 统计含零运行记录的 Agent |
| `RIGHT JOIN` | 保留右表全部行 | 少用，通常调换表序写成 LEFT JOIN |
| `FULL JOIN` | 两边都保留 | 对账、差异比对 |

`ON` 决定连接条件，`WHERE` 在连接后过滤；把左连接的过滤条件写进 `WHERE` 会退化成内连接。统计时用 `COUNT(r.id)` 而非 `COUNT(*)`，否则未关联行会被计为 1。

### 1.4 聚合、窗口函数与 CTE

- `GROUP BY` 把行折叠成组，`COUNT/SUM/AVG` 在组上计算；`FILTER` 做条件聚合：`COUNT(*) FILTER (WHERE status='succeeded')`。
- 窗口函数不折叠行，`ROW_NUMBER/RANK/DENSE_RANK` 做排名，`SUM(...) OVER (...)` 做累计。分组 TopK 是最高频题型：

```sql
WITH ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY agent_id ORDER BY created_at DESC, id DESC) AS rn
    FROM agent_runs
)
SELECT * FROM ranked WHERE rn <= 3;
```

### 1.5 PostgreSQL 特色：RETURNING 与 UPSERT

```sql
-- 原子扣减额度，同时拿回剩余值
UPDATE users SET quota = quota - 100
WHERE id = :uid AND quota >= 100
RETURNING quota;

-- 幂等登记：冲突就什么都不做
INSERT INTO task_requests (tenant_id, idempotency_key, status)
VALUES (:tenant_id, :key, 'pending')
ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
RETURNING id;

-- 冲突则更新
INSERT INTO eval_stats (agent_id, run_count)
VALUES (:agent_id, 1)
ON CONFLICT (agent_id)
DO UPDATE SET run_count = eval_stats.run_count + EXCLUDED.run_count;
```

`RETURNING` 让「写 + 读回」在一次往返完成；`ON CONFLICT` 把并发插入竞争交给唯一约束解决，是实现接口幂等的首选。

### 高频问法

- **问：`WHERE` 与 `HAVING` 区别？** 答：`WHERE` 在分组前过滤原始行，不能用聚合函数；`HAVING` 在分组后过滤组，可用聚合结果。
- **问：`INNER JOIN` 与 `LEFT JOIN` 区别？** 答：INNER 只保留匹配行，LEFT 保留左表全部行、右表缺失补 NULL。
- **问：SQL 逻辑执行顺序？** 答：FROM/JOIN → WHERE → GROUP BY → HAVING → 窗口 → SELECT → DISTINCT → ORDER BY → LIMIT。
- **问：怎么保证接口幂等？** 答：利用唯一约束 + `ON CONFLICT DO NOTHING RETURNING`，把「先查再插」的竞态交给数据库。

---

## 2. 表设计与数据建模

**一句话要点**：好的表设计是「稳定结构用关系型列、动态结构用 JSONB、多租户靠 tenant_id 与约束隔离、状态靠状态机与原子更新收敛」。

### 2.1 约束与主键

| 约束 | 作用 | 项目用法 |
|---|---|---|
| `PRIMARY KEY` | 唯一且非空的标识 | 代理主键，稳定不变 |
| `UNIQUE` | 唯一，允许多个 | `(tenant_id, idempotency_key)` 幂等 |
| `FOREIGN KEY` | 引用完整性 | `agent_runs.agent_id → agents.id` |
| `CHECK` | 值域约束 | `CHECK (jsonb_typeof(config)='object')` |
| `NOT NULL` | 非空 | 审计字段、外键 |

主键选型：自增 `BIGINT`（单调、紧凑、索引友好，适合内部表）对比 UUID（全局唯一、便于分布式与对外暴露，但随机写入会造成 B-tree 页分裂，可用 UUIDv7 或 `gen_random_uuid()` 配合周期性重建缓解）。

### 2.2 关系建模与 AgentHub 实体

```mermaid
flowchart TD
    U["User 用户"] --> AG["Agent 智能体"]
    AG --> RUN["AgentRun 运行记录"]
    RUN --> TC["ToolCall 工具调用"]
    RUN --> EV["Evidence 执行证据"]
    U --> KB["KnowledgeBase 知识库"]
    KB --> DOC["Document 文档"]
    U --> ER["EvaluationRun 评测任务"]
    ER --> RS["EvaluationResult 评测结果"]
```

- 一对一用附属表或 JSONB；一对多让多的一侧持 `*_id` 外键并建索引；多对多用中间表联合主键去重。

### 2.3 范式与反范式

三大范式消除冗余：1NF 字段原子、2NF 消除部分依赖、3NF 消除传递依赖。分析型与高并发读场景常做**反范式**：在 `agent_runs` 冗余 `agent_name`、在订单表冗余商品快照，用空间换掉 JOIN 与排序。原则是「写少读多、能容忍短暂不一致才冗余」，并明确由哪段代码负责同步。

### 2.4 JSONB：半结构化数据

Agent 的工具参数、模型配置、执行轨迹结构动态，适合 JSONB。划分原则：**稳定、高频查询、需要约束/关联/统计的进关系型列；结构不定、随 Provider 变的进 JSONB。**

```sql
CREATE TABLE tool_calls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES agent_runs(id),
    tool_name TEXT NOT NULL,
    arguments JSONB NOT NULL,
    result JSONB,
    status TEXT NOT NULL DEFAULT 'pending'
);

-- ->> 取文本，-> 取 jsonb；@> 判断包含；? 判断 key 存在
SELECT arguments ->> 'query' AS q FROM tool_calls WHERE arguments @> '{"top_k":10}'::jsonb;
-- 为 JSONB 建 GIN 索引支撑包含/存在查询
CREATE INDEX idx_tool_arguments ON tool_calls USING GIN (arguments);
```

代价：内部字段类型约束弱、更新大对象写入成本高、复杂路径查询难索引，需要 Pydantic Schema 在应用层保底校验。

### 2.5 审计字段、软删除与多租户

- 审计：`created_at TIMESTAMPTZ DEFAULT NOW()`、`updated_at`（触发器或应用维护）、`created_by`。
- 软删除：`deleted_at TIMESTAMPTZ`，查询恒带 `deleted_at IS NULL`；注意与唯一约束冲突，可用部分唯一索引 `UNIQUE (tenant_id, name) WHERE deleted_at IS NULL`。
- 多租户：统一 `tenant_id BIGINT NOT NULL`，所有唯一约束与外键带上 `tenant_id` 防跨租户误关联；数据库层再用 RLS 兜底（见第 10 章）。

### 2.6 状态机与幂等登记

任务状态用受限枚举收敛，例如 `pending → running → succeeded/failed/cancelled`，只允许合法边；状态转换用原子条件更新，避免两个 Worker 同时把同一任务从 `pending` 推进：

```sql
UPDATE agent_runs
SET status = 'running', worker_id = :worker
WHERE id = :run_id AND status = 'pending'
RETURNING id;
```

只有一行被更新的调用方获得执行资格。配置/文档这类需要「后写覆盖前写」的表，加 `version INT` 做乐观锁：`UPDATE ... SET version = version + 1 WHERE id=:id AND version=:v`。

### 高频问法

- **问：主键、唯一键、外键区别？** 答：主键唯一且非空、一张表一个；唯一键可多个、可空；外键引用另一表保证完整性。
- **问：自增 ID 与 UUID 如何选？** 答：内部高频写入用自增（紧凑、顺序），分布式或对外暴露用 UUID；随机 UUID 注意页分裂，可用 UUIDv7。
- **问：JSON 与 JSONB 区别？** 答：JSON 存原始文本、保留空白与键序；JSONB 存二进制、去重键、可建 GIN 索引，业务首选 JSONB。
- **问：软删除有什么坑？** 答：查询要恒带条件、唯一约束需部分索引、数据膨胀需归档，且统计口径要明确。

---

## 3. 索引原理与结构

**一句话要点**：索引是「用有序结构把全表扫描变成范围定位」，PostgreSQL 用堆表 + 独立索引（索引存 TID 指向堆表），联合索引遵循最左前缀，覆盖索引可做到 Index Only Scan。

### 3.1 为什么是 B+ 树

| 结构 | 范围查询 | 等值查询 | 磁盘友好 | 结论 |
|---|---|---|---|---|
| 哈希 | 差 | 极好 | 中 | 只适合等值 |
| 二叉/红黑树 | 中 | 好 | 差（树高） | 磁盘 I/O 太多 |
| B 树 | 好 | 好 | 好 | 数据也在内部节点，扇出略低 |
| B+ 树 | 极好 | 好 | 极好 | 叶子有序链表，范围扫描强 |

B+ 树所有数据在叶子、叶子间双向链表、内部节点只存键，扇出大、树高低（千万级数据通常 3~4 层），一次范围查询只需少量页访问。

```mermaid
flowchart TD
    Root["根节点 只存索引键"] --> L1["叶子页 有序 存键与 TID"]
    Root --> L2["叶子页 有序 存键与 TID"]
    L1 --> P["按 TID 访问堆表元组"]
    L2 --> P
    L1 --> N["叶子间双向链表 支撑范围扫描"]
    L2 --> N
```

### 3.2 堆表 vs 聚簇索引（PostgreSQL 与 MySQL 的核心差异）

| 对比 | PostgreSQL | MySQL InnoDB |
|---|---|---|
| 表数据组织 | Heap Table 堆表 | 主键聚簇索引 |
| 普通索引叶子 | 索引键 + TID（页号,偏移） | 索引键 + 主键值 |
| 取整行 | 索引 → TID → 堆表 | 二级索引 → 主键索引（回表） |
| 主键长度影响 | 只影响相关索引 | 影响所有二级索引体积 |

PostgreSQL 没有「回表」这一说，但普通索引仍要经 TID 访问堆表；`CLUSTER` 可一次性按索引重排物理顺序，后续写入不会自动维持。

### 3.3 索引类型

| 类型 | 适合 | 示例 |
|---|---|---|
| B-tree | 等值、范围、排序（默认） | `created_at`、`status` |
| Hash | 纯等值 | 低价值，少用 |
| GIN | 多值字段：JSONB、数组、全文 | `arguments`、`tsvector` |
| GiST | 几何、范围、近邻 | 空间数据 |
| BRIN | 超大且物理有序的表 | 按时间追加的日志/事件表 |

### 3.4 联合索引与最左前缀

```sql
CREATE INDEX idx_runs_tenant_status_time
ON agent_runs (tenant_id, status, created_at DESC);
```

```mermaid
flowchart TD
    A["联合索引 tenant_id, status, created_at"] --> B["先按 tenant_id 排序"]
    B --> C["tenant_id 相同再按 status 排序"]
    C --> D["前两者相同再按 created_at 排序"]
    D --> EFG["tenant_id 等值 → 用前缀<br/>tenant_id + status 等值 → 用前两列<br/>只给 status → 无连续定位区间"]
```

要点：
- 真正决定能否用索引的是 `CREATE INDEX` 的列顺序，不是 `WHERE` 书写顺序。
- 等值列放前面，范围/排序列放后面；`WHERE tenant_id=? AND status=? ORDER BY created_at DESC LIMIT 20` 正好被这条索引完全服务。
- 遇到范围查询（如 `b > 10`）后，后续列一般无法再缩小连续区间，但仍可在索引内做过滤。
- PG 18 起多列 B-tree 支持 Skip Scan，前导列不同值很少时可用后续列，但不要把优化寄托在它上面。

### 3.5 覆盖索引与 Index Only Scan

当查询需要的列都在索引里，PG 可走 Index Only Scan。用 `INCLUDE` 附加非搜索列：

```sql
CREATE INDEX idx_runs_query
ON agent_runs (agent_id, created_at DESC) INCLUDE (status, token_usage);

SELECT created_at, status, token_usage
FROM agent_runs WHERE agent_id = :aid ORDER BY created_at DESC LIMIT 20;
```

但 PG 有 MVCC 可见性检查，即使列全在索引，也可能回堆表确认版本；只有 Visibility Map 标记为全可见的页才能完全免回表。执行计划看 `Heap Fetches: 0` 才说明真正零回表。**覆盖索引尽可能消除回表，索引条件下推（MySQL ICP）减少不必要回表**，是两种不同思路。

### 3.6 部分索引与表达式索引

```sql
-- 只索引待执行任务，体积极小
CREATE INDEX idx_pending_runs ON agent_runs (created_at, id) WHERE status = 'pending';
-- 表达式索引支撑大小写不敏感检索
CREATE INDEX idx_users_email_lower ON users (lower(email));
```

部分索引适合「高频查询只命中少量数据」的场景（待办队列、未删除记录）；表达式索引让 `WHERE lower(email)=...` 也能用索引，否则函数包裹会让普通索引失效。

### 3.7 索引失效的常见场景

| 场景 | 原因 | 对策 |
|---|---|---|
| `WHERE f(col)=...` 函数包裹 | 索引用的是原始列值 | 建表达式索引 |
| 隐式类型转换 `varchar_col = 123` | 每行都要转换 | 类型对齐或显式转换 |
| `LIKE '%kw'` 前导通配 | 无法定位前缀 | 全文检索 / `pg_trgm` GIN |
| 不满足最左前缀 | 缺少前导列 | 调整索引列顺序 |
| 结果占表比例过高 | 全表扫描更便宜 | 让优化器选择，别强加索引 |
| 统计信息过期 | 估算错误走错计划 | `ANALYZE` 更新统计 |

### 高频问法

- **问：为什么用 B+ 树而非红黑树/哈希？** 答：B+ 树扇出大、树高低、叶子有序链表支持范围与排序，磁盘 I/O 少；哈希只支持等值，红黑树树高导致随机 I/O 多。
- **问：PostgreSQL 有回表吗？** 答：没有 InnoDB 式的「二级索引→主键索引」，但普通索引仍需经 TID 访问堆表；覆盖查询可走 Index Only Scan。
- **问：最左前缀是什么？** 答：联合索引按定义列顺序组织，查询缺前导列时后续列难以形成连续扫描区间；等值在前、范围排序在后。
- **问：为什么建了索引仍全表扫描？** 答：选择性低、结果占比高、统计过期、函数/隐式转换导致失效，或小表全扫更便宜。

---

## 4. 查询优化与执行计划

**一句话要点**：优化的第一步永远是 `EXPLAIN (ANALYZE, BUFFERS)` 看真实计划，围绕「扫描方式、估算偏差、JOIN 算法、深分页」四件事对症下药。

### 4.1 EXPLAIN 与 EXPLAIN ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM agent_runs WHERE tenant_id = 1001 AND status = 'running';
```

| 输出项 | 含义 |
|---|---|
| `Seq Scan` / `Index Scan` | 扫描方式 |
| `cost=0.42..215.30` | 估算启动成本..总成本（相对单位，非毫秒） |
| `rows=120 width=96` | 估算行数与平均行宽 |
| `actual time=... rows=... loops=...` | 真实耗时、每次平均行数、执行次数 |
| `Buffers: shared hit / read` | 命中共享缓冲区 / 需读入的页数 |
| `Rows Removed by Filter` | 被过滤掉的无效行数 |

`EXPLAIN ANALYZE` 会真正执行语句，分析写操作用事务包起来再回滚：`BEGIN; EXPLAIN ANALYZE UPDATE ...; ROLLBACK;`。

### 4.2 四种扫描方式

| 扫描方式 | 机制 | 适用 |
|---|---|---|
| Sequential Scan | 顺序遍历所有页 | 小表、结果占比高 |
| Index Scan | 索引定位 TID 再回堆表 | 少量精确/范围查询 |
| Index Only Scan | 索引内含全部列、可见性免回表 | 覆盖查询 |
| Bitmap Heap Scan | 先收集页位图、按页批量回堆表 | 中等选择性的多条件 |

Bitmap Scan 的价值在于把「多次随机回同一页」合并成「按页顺序访问」，范围条件较多、返回行中等时优于纯 Index Scan。

### 4.3 JOIN 三种底层算法

| 算法 | 机制 | 何时用 |
|---|---|---|
| Nested Loop | 外层每行去内层查一次 | 外表小、内表有索引 |
| Hash Join | 小表建哈希表，扫大表探测 | 大表等值连接、无合适索引 |
| Merge Join | 两边按连接键排序后归并 | 两边已有序或可走索引顺序 |

优化器按成本选算法；但若关联列缺索引，常被迫用低效 Hash Join 或全表 Nested Loop。给关联列建索引并 `ANALYZE`，是让计划变好的常规手段。

```mermaid
flowchart TD
    A["发现慢 SQL"] --> B["EXPLAIN 预估计划"]
    B --> C["EXPLAIN ANALYZE 看真实耗时与行数"]
    C --> D{"估算行数与实际偏差大"}
    D -->|"是"| E["ANALYZE 更新统计 或 改写查询"]
    D -->|"否"| F{"是否大表 Seq Scan"}
    F -->|"是"| G["补索引 部分索引 或 覆盖索引"]
    F -->|"否"| H{"JOIN 算法是否低效"}
    H -->|"是"| I["关联列建索引 让其走 Nested Loop 或 Hash Join"]
    H -->|"否"| J["深分页改写 减少回表 或拆分查询"]
```

### 4.4 深分页与游标分页

`LIMIT 20 OFFSET 1000000` 会先扫描并丢弃一百万行。改用键集分页（行值比较），并配联合索引：

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = :tid
  AND (created_at, id) < (:last_time, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT 20;

CREATE INDEX idx_runs_pagination ON agent_runs (tenant_id, created_at DESC, id DESC);
```

| 方式 | 优点 | 缺点 |
|---|---|---|
| OFFSET 分页 | 可跳页、实现简单 | 深页越翻越慢 |
| 游标分页 | 每页成本恒定 | 只能顺序翻、需稳定排序键 |

### 4.5 慢 SQL 排查流程

1. `pg_stat_statements` 找总耗时/调用次数最高的语句；
2. `pg_stat_activity` 看当前长事务、锁等待（`wait_event`、`state`）；
3. `EXPLAIN (ANALYZE, BUFFERS)` 定位扫描与估算偏差；
4. 补/改索引、`ANALYZE` 更新统计、改写查询、加限制。
5. 生产建索引用 `CREATE INDEX CONCURRENTLY`，避免长时间锁表。

### 高频问法

- **问：EXPLAIN 与 EXPLAIN ANALYZE 区别？** 答：前者只看优化器估算的计划；后者真正执行并给出实际耗时、行数、Buffers，会执行写操作。
- **问：`cost` 是毫秒吗？** 答：不是，是相对成本单位，用于比较计划；真实耗时看 `actual time`。
- **问：为什么估算行数会和实际差很多？** 答：统计信息过期、列间相关性、多条件选择率估算误差，靠 `ANALYZE` 或改写缓解。
- **问：深分页怎么优化？** 答：用键集分页替代大 OFFSET，并建立 `(过滤列, 排序列, 唯一列)` 的联合索引。

---

## 5. 事务与 ACID

**一句话要点**：事务用 `BEGIN/COMMIT/ROLLBACK` 把多条语句绑成原子单元，ACID 由锁与 MVCC（隔离性）、WAL（持久性）、undo/回滚（原子性）共同保证；业务代码的难点在事务边界与失败重试。

### 5.1 事务基本用法

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;   -- 异常时 ROLLBACK
```

PostgreSQL 默认自动提交：单条语句自成事务；显式 `BEGIN` 后直到 `COMMIT/ROLLBACK` 为一个事务。`SAVEPOINT sp` 可做部分回滚：`ROLLBACK TO sp` 只撤销其后的操作，适合「主流程失败但保留部分结果」的场景。

### 5.2 ACID 与实现机制

| 特性 | 含义 | PostgreSQL 靠什么保证 |
|---|---|---|
| 原子性 A | 全部成功或全部失败 | 事务状态 + 元组 xmin/xmax + 回滚 |
| 一致性 C | 约束与业务规则不被破坏 | 约束、触发器、应用逻辑 + 隔离 |
| 隔离性 I | 并发事务互不干扰 | MVCC 快照 + 各类锁 |
| 持久性 D | 提交后即使崩溃也不丢 | WAL 先落盘（fsync）再确认提交 |

一致性是目标，A/I/D 是手段；数据库保证约束级一致，业务级一致要靠正确的约束设计与事务边界。

### 5.3 并发异常（引子）

| 异常 | 现象 |
|---|---|
| 脏读 | 读到别的事务未提交的数据 |
| 不可重复读 | 同一事务两次读同一行结果不同 |
| 幻读 | 同一范围两次查，行数变了 |
| 更新丢失 | 两个事务基于同一旧值覆盖写 |
| 写偏斜 | 两事务各改不同行，合起来违反约束 |

这些异常由隔离级别与锁控制，详见第 6、7 章。

### 5.4 事务边界与 Agent 场景

原则：**事务尽量短，只包数据库操作，不把外部网络调用（LLM、工具 API、对象存储）放进事务**。因为数据库回滚删不掉已产生的外部副作用。

Agent 执行推荐的边界：
1. 事务 1：原子领取任务（`UPDATE ... WHERE status='pending' RETURNING`），短事务立即提交；
2. 事务外：调用模型与外部工具（长耗时）；
3. 事务 2：校验执行资格（fence）并写入结果，短事务提交。

对「数据库写入 + 发消息」这种跨系统写入，用 Outbox（见第 10 章）保证不双写失败。

### 5.5 事务失败重试

序列化冲突（`serialization_failure`）、死锁（`deadlock_detected`）属于可重试错误：捕获后**回滚并重跑整个事务**，配合指数退避。幂等键保证重试不产生重复副作用。

```python
for attempt in range(3):
    try:
        with engine.begin() as conn:   # 自动提交/回滚
            do_work(conn)
        break
    except (SerializationError, DeadlockDetected):
        time.sleep(0.05 * 2 ** attempt)
```

### 高频问法

- **问：ACID 怎么理解、怎么实现？** 答：原子性靠事务状态与回滚，一致性靠约束与业务规则，隔离性靠 MVCC 与锁，持久性靠 WAL 先落盘。
- **问：事务是不是越长越好？** 答：不是。长事务持有快照与锁，阻碍 VACUUM 回收旧版本、放大锁等待，应拆短。
- **问：为什么外部调用不要放事务里？** 答：数据库回滚无法撤销外部副作用，长事务还会拖垮并发；应事务外调用、事务内落库。
- **问：死锁/序列化失败怎么处理？** 答：视为可重试，回滚整个事务后按退避重跑，幂等键兜底。

---

## 6. 隔离级别与 MVCC

**一句话要点**：隔离级别决定「一个事务能看到别的并发事务到什么程度」；PostgreSQL 用堆表多版本 + 快照实现 MVCC，普通读不加锁、读写互不阻塞，默认 Read Committed，Repeatable Read 用单快照避免不可重复读与幻读。

### 6.1 四种隔离级别

| 隔离级别 | 脏读 | 不可重复读 | 幻读 | 实现要点 |
|---|---|---|---|---|
| Read Uncommitted | 可能 | 可能 | 可能 | PG 实际等同于 RC |
| Read Committed | 否 | 可能 | 可能 | 每条语句取新快照（PG 默认） |
| Repeatable Read | 否 | 否 | 否（快照） | 事务内复用首个快照 |
| Serializable | 否 | 否 | 否 | SSI 检测序列化冲突，冲突则中止 |

PostgreSQL 的 RC 与 RR 都不会脏读；RR 通过事务级快照让同一事务内读到一致视图，但**更新冲突时会报 `could not serialize access due to concurrent update`**，需要重试。MySQL InnoDB 默认 RR，靠 Next-Key Lock 处理幻读，与 PG 的快照思路不同。

### 6.2 PostgreSQL MVCC：元组版本

`UPDATE` 不原地覆盖，而是生成新元组版本，旧版本保留给仍需要它的快照：

| 系统列 | 作用 |
|---|---|
| `xmin` | 创建该版本的插入事务 ID |
| `xmax` | 删除/替换该版本的事务 ID（0 表示未删除） |
| `ctid` | 当前物理位置（页号, 偏移） |

```sql
SELECT xmin, xmax, ctid, * FROM accounts;
```

可见性判断的核心：一个版本对当前事务可见，当且仅当它的 `xmin` 已提交且在快照内可见，且它的 `xmax` 未提交或不在快照内（未被可见事务删除）。历史版本由 VACUUM 回收。

### 6.3 快照与可见性判断

快照记录「事务 ID 边界 + 创建时仍活跃的事务集合」，不是复制数据。判断当前版本是否可见：

```mermaid
flowchart TD
    A["读取一个元组版本"] --> B{"xmin 对应事务是否已提交"}
    B -->|"未提交"| X["不可见 跳过"]
    B -->|"已提交"| C{"xmin 是否早于快照可见边界"}
    C -->|"否 版本太新"| X
    C -->|"是"| D{"xmax 对应事务是否已提交且早于快照边界"}
    D -->|"是 已删除"| X
    D -->|"否"| V["可见 返回该版本"]
```

RC 与 RR 的唯一差别是**取快照的时机**：RC 每条语句取新快照（同一事务两次读可能不同）；RR 复用事务内第一条非事务控制语句建立的那一个快照（两次读一致）。

### 6.4 PostgreSQL vs MySQL MVCC

| 维度 | PostgreSQL | MySQL InnoDB |
|---|---|---|
| 历史版本位置 | 堆表中的旧元组 | Undo Log |
| 版本标识 | xmin / xmax | DB_TRX_ID / DB_ROLL_PTR |
| 可见性机制 | Snapshot | Read View |
| 历史清理 | VACUUM | Purge |
| 默认隔离级别 | Read Committed | Repeatable Read |
| 典型维护问题 | 死元组、表膨胀 | Undo 历史版本积累 |

核心思想相同：保留多版本、按快照选可见版本，让普通读写不互相阻塞。

### 6.5 VACUUM 与表膨胀

旧版本不再被任何快照需要后，VACUUM 才能回收其空间。长事务一直持有老快照，会阻止回收，导致表膨胀。监控死元组：`SELECT relname, n_dead_tup, n_live_tup FROM pg_stat_user_tables`；生产开启 autovacuum 并关注 `long_running` 事务。

### 高频问法

- **问：MVCC 解决什么问题？** 答：让普通读不加锁、读写互不阻塞，通过多版本 + 快照读到一致视图。
- **问：RC 与 RR 的核心区别？** 答：快照时机不同：RC 每条语句新快照（可能不可重复读），RR 事务内单快照（可重复读，更新冲突需重试）。
- **问：PG 和 MySQL 的 MVCC 区别？** 答：PG 把历史版本留在堆表由 VACUUM 清理；MySQL 放 Undo Log 由 Purge 清理；默认隔离级别也不同。
- **问：MVCC 能替代锁吗？** 答：不能。MVCC 只优化普通读，写写冲突、约束检查、串行化仍需要锁或 SSI。

---

## 7. 锁机制与并发控制

**一句话要点**：MVCC 处理读写冲突，锁处理写写与强一致场景；PostgreSQL 以行级锁为主、无间隙锁、用 SSI 做可串行化，`FOR UPDATE SKIP LOCKED` 是并发任务领取的利器。

### 7.1 锁的模式与粒度

| 锁 | 缩写 | 兼容性 | 用途 |
|---|---|---|---|
| 共享锁 | `FOR SHARE` | 多个共享可共存 | 读并锁定，防被改 |
| 排他锁 | `FOR UPDATE` | 与一切冲突 | 读并锁定，准备修改 |
| `FOR NO KEY UPDATE` | — | 比 FOR UPDATE 略弱 | 不涉及键值列的更新 |
| `FOR KEY SHARE` | — | 只挡键值修改 | 保护外键引用 |

表级锁由语句自动获取：`SELECT` → `ACCESS SHARE`，`INSERT/UPDATE/DELETE` → `ROW EXCLUSIVE`，`TRUNCATE/DROP/多数 ALTER` → `ACCESS EXCLUSIVE`（阻塞所有读写，DDL 要挑时间或 `CONCURRENTLY`）。

### 7.2 悲观锁与行锁

```sql
BEGIN;
SELECT balance FROM accounts WHERE id = 1 FOR UPDATE;  -- 锁定这一行
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
COMMIT;  -- 提交后释放行锁
```

悲观锁先锁后改，适合高冲突场景；乐观锁用版本号条件更新（`WHERE version=:v`），冲突时重试，适合低冲突、读多写少。选择依据是冲突概率与重试成本。

### 7.3 MySQL 的记录锁、间隙锁与 Next-Key Lock

```mermaid
flowchart TD
    T["索引值 10 20 30 40"] --> R["记录锁锁定 20 本身"]
    R --> RU["更新 20 被阻塞"]
    T --> G["间隙锁锁定开区间 10 到 20"]
    G --> GI["插入 15 被阻塞 等待"]
    T --> N["Next-Key Lock 锁定 10 到 20 闭区间"]
    N --> NB["既防更新 20 又防插入 15"]
```

InnoDB 的 RR 用 Next-Key Lock（记录锁 + 前向间隙锁）在锁定读时防幻读；PostgreSQL 没有间隙锁，RR 的幻读由事务快照消除，Serializable 用 SSI 跟踪读写依赖、检测到序列化异常就中止之一。

### 7.4 FOR UPDATE SKIP LOCKED：并发任务领取

普通 `FOR UPDATE` 会让第二个 Worker 卡在同一行上等；`SKIP LOCKED` 直接跳过被锁行，实现多 Worker 并发消费：

```sql
WITH candidate AS (
    SELECT id FROM agent_runs
    WHERE status = 'pending'
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE agent_runs AS r
SET status = 'running', worker_id = :worker, started_at = NOW()
FROM candidate
WHERE r.id = candidate.id
RETURNING r.*;
```

| 写法 | 遇到冲突行锁 |
|---|---|
| `FOR UPDATE` | 等待 |
| `FOR UPDATE NOWAIT` | 立即报错 |
| `FOR UPDATE SKIP LOCKED` | 跳过被锁行 |

配合部分索引 `CREATE INDEX ... WHERE status='pending'`，领取开销极低。注意 `SKIP LOCKED` 不保证严格全局 FIFO。

### 7.5 执行租约与 Fencing Token

只有 `running` 状态无法区分「还在跑」和「已宕机」。加租约与栅栏令牌，让过期执行者的写入被拒绝：

```sql
-- 领取：pending 或 租约已过期的 running 都可被重新领取
WITH candidate AS (
    SELECT id FROM agent_runs
    WHERE status = 'pending' OR (status = 'running' AND lease_until <= NOW())
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE agent_runs AS r
SET status = 'running',
    worker_id = :worker,
    lease_until = NOW() + INTERVAL '60 seconds',
    lease_fence = lease_fence + 1
FROM candidate
WHERE r.id = candidate.id
RETURNING r.id, r.lease_fence;

-- 提交结果：fence 不匹配或租约过期则更新 0 行，拒绝旧执行者
UPDATE agent_runs
SET status = 'succeeded', finished_at = NOW()
WHERE id = :run_id AND worker_id = :worker
  AND lease_fence = :fence AND status = 'running' AND lease_until > NOW()
RETURNING id;
```

### 7.6 死锁

死锁是两个事务互相等待对方持有的锁。PostgreSQL 有死锁检测，会在 `deadlock_timeout`（默认 1s）后中止其中一个。减少死锁：**固定加锁顺序**（如按主键升序更新）、缩短事务、减少一次事务涉及的锁数量、必要时用 `SELECT ... FOR UPDATE` 一次性按顺序锁全所需行。

### 高频问法

- **问：PostgreSQL 有间隙锁吗？** 答：没有。RR 靠事务快照避免幻读，Serializable 用 SSI 检测冲突；MySQL RR 用 Next-Key Lock。
- **问：`FOR UPDATE` 和 `FOR SHARE` 区别？** 答：前者排他锁，阻塞其他读写锁；后者共享锁，多个共享可共存，阻塞排他。
- **问：怎么让多个 Worker 并发领取任务？** 答：`SELECT ... FOR UPDATE SKIP LOCKED` + 原子 `UPDATE RETURNING`，配合部分索引。
- **问：怎么防止过期执行者覆盖结果？** 答：租约 `lease_until` + 单调递增 `lease_fence`，提交时校验 fence 与租约。
- **问：怎么减少死锁？** 答：统一加锁顺序、缩短事务、减少锁粒度与数量。

---

## 8. 存储、WAL 日志与高可用

**一句话要点**：数据以 8KB 页为单位存在堆表，修改先改 Shared Buffers 并写 WAL，提交只需 WAL 落盘；Checkpoint 控制恢复范围，VACUUM 回收旧版本，WAL 同时支撑崩溃恢复、流复制与 PITR。

### 8.1 页面、元组与 Shared Buffers

- 数据页默认 8KB，页内是元组（行版本）；堆表按页组织，索引通过 TID 定位。
- `Shared Buffers`（`shared_buffers`）缓存数据页，读写先命中这里；脏页由后台写进程延迟刷盘。
- 大字段用 TOAST 溢出到独立表，避免撑爆页面。

### 8.2 WAL：预写日志

核心规则：**修改后的数据页落盘前，对应 WAL 必须先持久化**。执行 `UPDATE` 时改 Shared Buffers 中的数据页并追加 WAL，`COMMIT` 时只需 `fsync` WAL 即返回成功，数据页之后异步刷盘。WAL 把随机写转成顺序追加，兼顾性能与持久性。

| 用途 | 作用 |
|---|---|
| Crash Recovery | 崩溃后重放 WAL 恢复未刷盘的数据页 |
| Replication | 把 WAL 流式发送到从库重放 |
| PITR | 基础备份 + WAL 归档，恢复到任意时间点 |

`LSN`（日志序列号）标识 WAL 位置，类似 Kafka offset；`SELECT pg_current_wal_lsn();` 查看当前位点。

### 8.3 WAL 与流复制时序

```mermaid
sequenceDiagram
    participant C as 客户端
    participant P as 主库进程
    participant W as WAL 日志
    participant S as 从库
    C->>P: 执行 UPDATE 并 COMMIT
    P->>P: 修改 Shared Buffers 数据页
    P->>W: 追加 WAL 记录并 fsync
    W-->>P: WAL 持久化完成
    P-->>C: 返回提交成功
    P->>S: 流式复制发送 WAL
    S->>S: 重放 WAL 达到一致状态
```

### 8.4 Checkpoint

Checkpoint 把脏页刷盘并记录恢复起点，让崩溃恢复只需从最近检查点重放，而非从头。频率权衡：太频繁刷盘压力大，太低则 WAL 膨胀、恢复变慢。相关参数 `checkpoint_timeout`、`max_wal_size`、`checkpoint_completion_target`（把刷盘摊平到检查点周期内）。

### 8.5 MySQL 三日志与两阶段提交

| 日志 | 归属 | 作用 |
|---|---|---|
| Redo Log | InnoDB | 崩溃恢复，思路同 WAL |
| Undo Log | InnoDB | 事务回滚 + MVCC 历史版本 |
| Binlog | Server 层 | 复制、增量恢复、CDC |

Redo 与 Binlog 需一致，故用两阶段提交：

```mermaid
sequenceDiagram
    participant E as 执行器
    participant R as Redo Log
    participant B as Binlog
    E->>R: 写 redo 并标记 prepare
    E->>B: 写 binlog 并 fsync
    E->>R: 标记 commit
    Note over R,B: 崩溃恢复时 redo 已 commit 则提交 仅 prepare 则看 binlog 是否完整决定提交或回滚
```

PostgreSQL 的 WAL 同时承担 Redo 与复制职责，无需 redo/binlog 两套日志的两阶段协调。

### 8.6 VACUUM 与回收

`VACUUM` 清理死元组、复用空间，但不归还操作系统（`VACUUM FULL` 重写表并归还，但会长时间锁表）；`ANALYZE` 更新统计信息供优化器估算。Autovacuum 自动触发，长事务会阻塞回收导致膨胀。HOT Update 允许新版本与旧版本同页且不改索引列时不更新索引，减少开销。

### 8.7 复制、备份与高可用

| 方式 | 说明 |
|---|---|
| 物理流复制 | 传 WAL 字节流，从库与主库物理一致，整库复制 |
| 逻辑复制 | 按表发布/订阅变更，可跨版本、选择性复制，CDC 常用 |
| `pg_dump` / `pg_dumpall` | 逻辑备份，跨版本可读，恢复慢 |
| `pg_basebackup` + WAL 归档 | 物理基础备份，配合 PITR |
| 同步复制 | `synchronous_commit=on`，主库等从库确认，RPO 小但延迟高 |

RPO（可容忍丢失的数据量）与 RTO（恢复所需时间）是选型的核心指标；读写分离要处理复制延迟，关键读走主库或加 `synchronous_commit`。

### 高频问法

- **问：为什么先写 WAL 比直接写数据页快？** 答：WAL 顺序追加，把分散随机写合并成一次顺序 fsync，提交只需保证日志落盘。
- **问：Checkpoint 作用？** 答：刷脏页并推进恢复起点，缩短崩溃恢复时间、允许回收旧 WAL。
- **问：PostgreSQL 为什么需要 VACUUM？** 答：MVCC 留下旧版本，VACUUM 回收死元组空间、更新可见性，防止表膨胀。
- **问：MySQL 为什么要两阶段提交？** 答：保证 Redo（存储引擎）与 Binlog（Server 层）一致，崩溃恢复时据此决定提交或回滚。
- **问：流复制和逻辑复制的区别？** 答：流复制传 WAL 字节流、整库物理一致；逻辑复制按行/表发布变更，可跨版本、可选择性、适合 CDC。

---

## 9. Python、SQLAlchemy 与 FastAPI 数据库开发

**一句话要点**：Engine 应用级复用并管理连接池，Session 按请求创建、管理事务与身份映射；FastAPI 用依赖注入每个请求给一个 Session，事务边界放在 Service 层，异步场景用 AsyncSession 且切勿跨协程共享。

### 9.1 驱动与 Engine

| 驱动 | 特点 |
|---|---|
| `psycopg`（3.x） | 同步/异步均可，现代首选 |
| `asyncpg` | 纯异步高性能，SQLAlchemy 异步方言底层 |
| `psycopg2` | 老牌同步驱动，逐步被 psycopg3 取代 |

```python
from sqlalchemy import create_engine
engine = create_engine(
    "postgresql+psycopg://user:pwd@localhost:5432/agenthub",
    pool_size=10, max_overflow=5, pool_timeout=10,
    pool_recycle=1800, pool_pre_ping=True,
)
```

Engine 进程内单例、延迟建连；连接池复用连接，避免每次请求都做 TCP + 认证。

### 9.2 Engine、Connection、Session 与连接池

```mermaid
flowchart TD
    App["FastAPI 应用进程"] --> Engine["Engine 应用级单例"]
    Engine --> Pool["连接池 pool_size 加 max_overflow"]
    Pool --> C1["连接 1"]
    Pool --> C2["连接 2"]
    Req["每个请求"] --> Session["独立 Session"]
    Session --> Pool
    Session --> Tx["begin flush commit rollback"]
    Tx --> C1
```

| 对象 | 生命周期 | 是否共享 |
|---|---|---|
| Engine / 连接池 | 进程级 | 是 |
| `sessionmaker` | 进程级 | 是 |
| Session | 单请求/单工作单元 | 否 |
| Connection | 一次使用 | 否 |

### 9.3 模型定义

```python
from sqlalchemy import BigInteger, String, DateTime, func, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (Index("idx_agent_tenant_status", "tenant_id", "status"),)
```

`default` 由 SQLAlchemy 在插入时给值，`server_default` 由数据库维护；直接用 SQL 写入时只有 `server_default` 生效。

### 9.4 Session 生命周期与 flush/commit

| 操作 | 含义 |
|---|---|
| `add` | 放入 Session，尚未发 SQL |
| `flush` | 把 pending 变更发出 SQL，但不提交事务 |
| `commit` | 提交事务并默认 expire 对象，下次访问触发重新查询 |
| `refresh` | 主动从库刷新对象属性 |
| `rollback` | 回滚事务并把对象状态还原 |

```python
from sqlalchemy.orm import sessionmaker
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

with SessionLocal() as session:
    with session.begin():            # 自动 commit / 异常 rollback
        run = AgentRun(agent_id=1, status="running")
        session.add(run)
        session.flush()              # 需要 run.id 时先 flush
        session.add(ToolCall(run_id=run.id, tool_name="search"))
```

Session 自带 Identity Map（同一事务同一主键只有一份对象）与 Unit of Work（flush 时统一编排 SQL）；Session 非线程/协程安全，不能跨请求共享。

### 9.5 异步与 FastAPI 依赖注入

```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

engine = create_async_engine(DATABASE_URL, pool_size=10, max_overflow=5, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_db():
    async with SessionLocal() as session:
        yield session        # 请求结束自动关闭

@app.get("/runs/{run_id}")
async def get_run(run_id: int, db=Depends(get_db)):
    return await db.get(AgentRun, run_id)
```

异步下所有 DB 操作都要 `await`；`AsyncSession` 不能被多个协程并发使用。异步里忌懒加载（会触发 `MissingGreenlet`），用 `selectinload`/`joinedload` 预加载。

### 9.6 连接池容量

连接总数 = 进程数 ×（`pool_size + max_overflow`）。4 个 uvicorn worker、每进程 15 连接即 60 条，再加 Celery Worker 与后台服务，需与 `max_connections` 对齐。池耗尽处理：确保 Session 关闭、缩短事务、优化慢 SQL、必要时引入 PgBouncer（事务级池化提高复用）。**连接池不是越大越好**，数据库 CPU/内存/锁竞争才是上限。

### 9.7 Alembic 迁移

```bash
alembic init -t async alembic
alembic revision --autogenerate -m "add tenant_id"
alembic upgrade head
```

`create_all()` 只建缺失的表，不负责已有表结构演进；生产用 Alembic 管理版本（`alembic_version` 表记录当前版本）。大表加 `NOT NULL` 字段用 Expand–Contract：先加可空列 → 部署兼容代码 → 分批回填 → 再加约束。

### 9.8 N+1 与 SQL 注入

- N+1：循环里逐条懒加载关联对象，产生 1 + N 条查询；用 `selectinload`（分两次 IN 查询）或 `joinedload`（JOIN 一次取回）解决。异步场景必须预加载。
- SQL 注入：一律参数化（`text("... WHERE id=:id")` 或 ORM 表达式），不拼字符串；动态排序列用白名单映射，绝不直接拼用户输入。

### 高频问法

- **问：Engine、Connection、Session 区别？** 答：Engine 管连接池与方言，进程级单例；Connection 是一次连接封装；Session 是 ORM 工作单元，按请求创建。
- **问：flush 与 commit 区别？** 答：flush 发 SQL 但不提交（可拿自增 ID），commit 提交事务。
- **问：为什么 Session 不能跨线程/协程共享？** 答：它持有连接与事务状态、身份映射，非并发安全，共享会串事务。
- **问：N+1 怎么解决？** 答：用 `selectinload`/`joinedload` 预加载，或一次 JOIN 取回关联数据。
- **问：连接池耗尽怎么办？** 答：查 Session 泄漏、缩短事务、优化慢 SQL、限流，再考虑 PgBouncer。

---

## 10. AI Agent 项目实战与高频面试题

**一句话要点**：把 PostgreSQL 当作 Agent 平台的「事实来源」——评测与执行证据用关系表 + JSONB 快照，任务领取用 `SKIP LOCKED` + 租约，生产消费用 Outbox 保证不双写，多租户用 tenant_id + RLS 兜底，向量检索用 pgvector。

### 10.1 Agent 核心数据模型

| 表 | 关键字段 | 设计要点 |
|---|---|---|
| `agents` | id, tenant_id, name, config JSONB | 配置随 Provider 用 JSONB |
| `agent_runs` | id, agent_id, status, worker_id, lease_until, lease_fence | 状态机 + 租约 |
| `tool_calls` | run_id, tool_name, arguments JSONB, result JSONB | 动态参数用 JSONB + GIN |
| `evaluation_runs` | id, dataset_id, status, config_snapshot JSONB | 保存配置快照可复现 |
| `evaluation_results` | run_id, case_id, score, latency_ms, model_name | 与证据分离，便于重评分 |
| `document_chunks` | document_id, content, embedding VECTOR | RAG 切片 + 向量 |

### 10.2 RAG 元数据与一致性

文档入库流程：上传 → 解析切片 → 生成 embedding → 写 `documents`/`document_chunks` → 标记 `status='ready'`。关键点：
- 用**索引版本**（`index_version`）区分不同批次的 chunk，重建索引时写新版本、切换后再清理旧版本，避免读到半成品。
- 业务元数据（tenant、kb、状态、软删）留在关系列，向量放 `VECTOR`；检索时先按 `tenant_id`/`kb_id`/`status` 过滤再算距离（见 10.5）。
- PostgreSQL 与独立向量库之间用 Outbox + 对账保证最终一致：定期比对文档集合，补齐缺失或删除多余向量。

### 10.3 评测任务与执行证据

- **执行证据与评分分离**：`evaluation_evidence` 存原始轨迹与工具输出，`evaluation_results` 存打分。证据不可变，评分可随评分器升级重算，保留历史结果。
- **配置快照**：任务创建时把模型、prompt、参数写入 `config_snapshot`，保证事后可复现，避免「配置漂移导致结果对不上」。
- Interview-Forge 判题提交记录：`submissions(id, tenant_id, problem_id, language, code, status, score, runtime_ms, created_at)`，`(tenant_id, problem_id, created_at)` 建索引支撑列表分页，`status` 用部分索引快速取待判任务。

### 10.4 Outbox：数据库与消息的一致性

双写问题：先写库再发消息，任一步失败就产生「有任务没消息」或「有消息没任务」。Outbox 把业务写入与事件写入放进同一事务：

```sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    attempt_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ
);
```

```mermaid
flowchart TD
    A["FastAPI 请求"] --> B["开启数据库事务"]
    B --> C["插入业务表 evaluation_runs"]
    B --> D["插入 outbox_events"]
    C --> E["同一事务 COMMIT"]
    D --> E
    E --> F["Publisher 轮询待发布事件"]
    F --> G["发布到 Redis Stream 或 Kafka"]
    G --> H["Worker 消费并幂等处理"]
```

Publisher 用 `SKIP LOCKED` 领取待发事件；发送成功后标记 `published_at`。若「已发送未标记」就宕机，会重复发布，消费者用 Inbox 表（`processed_events(consumer_name, event_id)` 联合主键）去重，实现至少一次 + 幂等。

### 10.5 pgvector 与向量索引

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE document_chunks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    document_id BIGINT NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(1024)
);

-- 业务过滤 + 语义检索一次完成
SELECT c.content, c.embedding <=> :qvec AS distance
FROM document_chunks c JOIN documents d ON c.document_id = d.id
WHERE d.tenant_id = :tid AND d.knowledge_base_id = :kb AND d.status = 'ready'
ORDER BY c.embedding <=> :qvec
LIMIT 10;
```

| 运算符 | 含义 |
|---|---|
| `<->` | 欧氏距离 L2 |
| `<=>` | 余弦距离 |
| `<#>` | 负内积 |

| 索引 | 结构 | 调优参数 |
|---|---|---|
| HNSW | 多层近邻图 | `m`、`ef_construction`、`ef_search` |
| IVFFlat | 聚类倒排 | `lists`、`probes` |

HNSW 构建慢、内存高但召回好，常作首选；IVFFlat 需先有代表性数据聚类、构建快。`ORDER BY embedding <=> ... LIMIT k` 才会触发 ANN 索引。**ANN 召回率**衡量近似索引还原精确最近邻的能力，**RAG 召回率**衡量检索结果覆盖标准证据的能力，二者不是一回事。

### 10.6 多租户与 RLS

先用 `tenant_id` 做应用层隔离，再用 RLS 兜底防漏条件：

```sql
ALTER TABLE agents ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON agents TO app_role
USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::BIGINT)
WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::BIGINT);

BEGIN;
SELECT set_config('app.tenant_id', '1001', true);  -- true 表示仅当前事务
SELECT * FROM agents;   -- 自动只返回该租户
COMMIT;
```

`USING` 限制可读旧行，`WITH CHECK` 限制写入/修改后的新行；`FORCE` 让表所有者也被约束；应用必须用受限角色并绑定租户上下文，不能把自定义变量当作认证手段。

### 10.7 综合面试题（要点式）

- **为什么 AgentHub 选 PostgreSQL？** 关系 + JSONB + 事务 + `SKIP LOCKED` + RLS + pgvector 一体，减少组件数量，业务与向量可同事务。
- **PostgreSQL、Redis、向量库如何分工？** PG 存事实与一致性数据，Redis 做缓存/限流/临时状态/分布式锁，向量库做大规模语义检索；PG 用 Outbox 与它们最终一致。
- **如何保证工具调用幂等？** `(tenant_id, logical_action_id)` 唯一约束 + `ON CONFLICT DO NOTHING RETURNING`；副作用的工具再加下游幂等键。
- **如何设计可故障恢复的任务系统？** `pending/running/succeeded/failed` 状态机 + `SKIP LOCKED` 领取 + `lease_until`/`lease_fence` 续期与栅栏 + 超时回收 + 证据落库。
- **Outbox 与 CDC 区别？** Outbox 由应用在同一事务写事件表、Publisher 轮询/订阅；CDC 直接读 WAL/binlog 捕获变更，二者可结合。
- **PostgreSQL 与 MySQL 核心区别（背诵版）**：堆表 vs 聚簇索引；每索引存 TID vs 二级索引存主键；MVCC 旧元组 + VACUUM vs Undo Log + Purge；默认 RC vs RR；无间隙锁 + SSI vs Next-Key Lock；`FOR UPDATE SKIP LOCKED` 与 JSONB/GIN/RLS/pgvector 更成熟。

### 10.8 SQL 手写题要点

| 题型 | 关键写法 | 考点 |
|---|---|---|
| 分组统计 | `GROUP BY agent_id` + `COUNT/AVG` | 聚合 |
| 分组后过滤 | `HAVING COUNT(*) > 100` | WHERE vs HAVING |
| 含零关联 | `LEFT JOIN` + `COUNT(r.id)` | 左连接、NULL |
| 无关联数据 | `WHERE NOT EXISTS (SELECT 1 ...)` | 反连接 |
| 第二高分 | `MAX(score) WHERE score < (SELECT MAX(score) ...)` | 子查询 |
| 分组 TopK | `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` + 外层 `rn<=k` | 窗口函数 |
| 排行榜 | `DENSE_RANK() OVER (ORDER BY avg_score DESC)` | 排名区别 |
| 成功率 | `COUNT(*) FILTER (WHERE status='succeeded')::numeric / COUNT(*)` | 条件聚合 |
| 累计/移动平均 | `SUM(...) OVER (PARTITION BY ... ORDER BY ... ROWS BETWEEN ...)` | Window Frame |
| 游标分页 | `WHERE (created_at, id) < (:t, :id) ORDER BY created_at DESC, id DESC LIMIT 20` | 行值比较、深分页 |
| 原子条件更新 | `UPDATE ... WHERE status='pending' RETURNING id` | 行锁、状态机 |
| 幂等登记 | `INSERT ... ON CONFLICT (tenant_id, key) DO NOTHING RETURNING id` | 唯一约束、UPSERT |

必练：`GROUP BY/HAVING`、`JOIN`、分组 TopK、条件更新、UPSERT 五类能脱稿写出。

### 高频问法

- **问：Agent 系统里 PostgreSQL 承担什么？** 答：事实来源：业务实体、任务状态、执行证据、评测结果、租户与权限，配合 JSONB 与 pgvector。
- **问：如何防止评测任务重复创建？** 答：创建请求带幂等键，唯一约束 + `ON CONFLICT` 保证只建一次。
- **问：为什么证据与评分分表？** 答：证据不可变、评分可随评分器迭代重算，分表便于保留历史与重评分。
- **问：向量检索召回高但 RAG 效果差？** 答：可能是 Embedding 质量或切片策略问题，也可能是业务过滤后候选不足；ANN 召回高不等于证据相关。
- **问：如何做多租户隔离？** 答：应用层强制 `tenant_id` 条件 + 联合外键防跨租户，数据库层 RLS 兜底，其他存储各自隔离。
