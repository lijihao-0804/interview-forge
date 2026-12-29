# MySQL：索引、事务、MVCC 与优化

> 目标读者：准备大厂校招或后端社招的 Java 候选人。MySQL 是数据存储方向权重最高、追问最深的一门核心课。  
> 阅读方式：第一遍按第 1~11 章顺序通读并跑一遍关键 SQL；面试前重点回看第 4、6、7、8、9 章；冲刺阶段直接刷第 12 章自测表与工单复盘。  
> 配套课程：分布式事务与高可用复制集群（MHA、MGR、半同步）在《分布式基础》展开，本课聚焦 MySQL 8.0 + InnoDB 单机内核、主从基础与 SQL 工程实战。

## 1. 怎么用这份笔记

- **先架构后细节**：第 3 章把一条 SQL 从连接器到存储引擎的链路走通，后面所有概念（索引、锁、日志、缓冲池）都有位置可放；
- **抓牢面试六件套**：索引（B+ 树）、事务（ACID）、隔离级别、MVCC、锁、三大日志是必考主线，要求既能讲清定义，也能画图推导；
- **结合真实 SQL 验证**：全书围绕一套极简的电商订单/库存表（`stock` + `orders`）展开，配 MySQL 8.0 可直接运行的 SQL、`EXPLAIN` 与双会话并发实验，比死背结论可靠得多；
- **以“能排查故障”收尾**：第 12 章汇总了高频自测题、考前速记以及跨书实训“工单 417”（提交超时后如何查证并安全重试，避免重复扣库存）。

### 1.1 实验环境检查（MySQL 8.0）

建议在本地可丢弃的 MySQL 8.0.22+（InnoDB 默认引擎）实验库中开启两个独立会话（记作会话 A、会话 B）做并发练习，不要连业务库：

```sql
SELECT VERSION(), CONNECTION_ID(), DATABASE(),
       @@session.autocommit, @@session.transaction_isolation,
       @@innodb_page_size;
```

确认两个窗口的 `CONNECTION_ID()` 不同，默认 `autocommit = 1`、`transaction_isolation = REPEATABLE-READ`、`innodb_page_size = 16384`（16 KB）。

## 目录

- [1. 怎么用这份笔记](#1-怎么用这份笔记)
- [2. 学习地图：MySQL 考什么](#2-学习地图mysql-考什么)
- [3. 架构与存储引擎](#3-架构与存储引擎)
- [4. 索引与 B+ 树](#4-索引与-b-树)
- [5. 事务与 ACID](#5-事务与-acid)
- [6. 并发问题与隔离级别](#6-并发问题与隔离级别)
- [7. MVCC 原理](#7-mvcc-原理)
- [8. 锁机制](#8-锁机制)
- [9. 日志体系：binlog、redo log、undo log](#9-日志体系binlogredo-logundo-log)
- [10. SQL 优化](#10-sql-优化)
- [11. 分库分表](#11-分库分表)
- [12. 高频自测题与参考资料](#12-高频自测题与参考资料)

---

## 2. 学习地图：MySQL 考什么

MySQL 是校招后端面试的第一主角：索引、事务、隔离级别、MVCC、锁、日志、SQL 优化几乎每场必问，而且面试官极爱沿着一条线连环追问。

### 2.1 高频考点与面试权重

| 主题 | 大厂高频考点 | 面试权重 |
|---|---|---|
| 架构与引擎 | Server 层 vs 存储引擎层、SQL 执行流程、InnoDB vs MyISAM、Buffer Pool | ★★★ |
| 索引 | B+ 树结构与树高计算、聚簇/二级索引、回表、覆盖索引、最左前缀、ICP、索引失效 | ★★★★★ |
| 事务 | ACID 底层保证、WAL、并发扣库存、错误回滚边界 | ★★★★★ |
| 隔离级别 | 脏读/不可重复读/幻读、丢失更新、4 种隔离级别、RR vs RC、快照读 vs 当前读 | ★★★★★ |
| MVCC | 隐藏列、undo log 版本链、ReadView 可见性规则、RC 与 RR 差异 | ★★★★★ |
| 锁机制 | 表锁/MDL/意向锁、记录锁/间隙锁/临键锁、死锁检测与排查、乐观锁 vs 悲观锁 | ★★★★★ |
| 日志体系 | redo log / undo log / binlog 对比、“双 1”刷盘、两阶段提交、主从复制与延迟 | ★★★★ |
| SQL 优化 | 慢查询、`EXPLAIN` / `EXPLAIN ANALYZE`、深分页、游标分页、`COUNT` 系列 | ★★★★ |
| 分库分表 | 垂直/水平拆分、分片键、全局主键（雪花 ID/号段）、跨片归并、平滑扩容 | ★★★★ |

### 2.2 知识体系图

```mermaid
flowchart TD
    root[MySQL InnoDB] --> a[架构与引擎]
    root --> b[索引与 B+ 树]
    root --> c[事务与隔离]
    root --> d[锁与日志]
    root --> e[优化与扩展]
    a --> a1[Server 层 / Buffer Pool / 双写]
    b --> b1[聚簇与二级索引 / 回表 / 覆盖 / ICP]
    c --> c1[ACID / MVCC / ReadView / 隔离级别]
    d --> d1[行锁 / 间隙锁 / 临键锁 / redo·undo·binlog]
    e --> e1[EXPLAIN / 深分页 / 分库分表]
```

### 2.3 学习方法与考法样板

1. **以 InnoDB 为唯一主线**：现代生产默认引擎，事务、MVCC、行锁、crash-safe 全在它身上；
2. **把机制串成因果链**：隔离级别 → MVCC + 锁 → undo/redo/binlog → 崩溃恢复，串起来讲就是高分回答；
3. **每个结论都能落到 SQL 与 `EXPLAIN`**：不要只背“会失效”，要能说出为什么失效以及怎么在执行计划里验证。

**典型连环追问样板**：

- **索引**：先答 B+ 树结构，再算树高（16 KB 页 / 14 B 索引项 ≈ 1170 扇出），再答行宽增大或改用 UUID 主键为何导致树变高、覆盖索引为何免回表；
- **隔离级别**：先答四级隔离与三类并发问题，再答 InnoDB 为何默认 RR、MVCC 如何实现快照读、RR 下当前读为何用临键锁防幻读；
- **两阶段提交**：先答 `prepare → 写 binlog → commit` 流程，再逐崩溃点推导恢复行为，最后区分单机两阶段提交与分布式 2PC/XA。

### 2.4 贯穿全书的实验表（MySQL 8.0）

后面的索引、事务、锁、分页与故障复盘都共用下面两张极简业务表（库存表 `stock` 与订单表 `orders`），核心业务不变量是：无补货/退货时，**`初始库存 = 可售库存 + 未取消订单件数之和`**，且同一用户用同一请求号重试至多生成一张订单。

```sql
CREATE DATABASE IF NOT EXISTS forge_shop CHARACTER SET utf8mb4;
USE forge_shop;

CREATE TABLE stock (
  sku INT PRIMARY KEY,
  title VARCHAR(60) NOT NULL,
  initial_qty INT NOT NULL,
  available INT NOT NULL,
  ver BIGINT NOT NULL DEFAULT 0,
  CHECK (initial_qty >= 0),
  CHECK (available BETWEEN 0 AND initial_qty)
) ENGINE=InnoDB;

CREATE TABLE orders (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  request_id VARCHAR(40) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  sku INT NOT NULL,
  qty INT NOT NULL,
  price_cent INT NOT NULL,
  status VARCHAR(12) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  created_at DATETIME(6) NOT NULL,
  paid_at DATETIME(6) NULL,
  UNIQUE KEY uq_request (user_id, request_id),
  KEY ix_sku (sku),
  KEY ix_feed (user_id, created_at, id, status),
  CONSTRAINT fk_stock FOREIGN KEY (sku) REFERENCES stock(sku),
  CHECK (qty > 0 AND price_cent >= 0),
  CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
  CHECK ((status = 'PAID' AND paid_at IS NOT NULL)
      OR (status <> 'PAID' AND paid_at IS NULL))
) ENGINE=InnoDB;

INSERT INTO stock (sku, title, initial_qty, available) VALUES
 (10, '键盘', 6, 2), (20, '鼠标', 5, 3), (30, '支架', 4, 4);

INSERT INTO orders
 (id, user_id, request_id, sku, qty, price_cent, status, created_at, paid_at)
VALUES
 (101, 7, 'a', 10, 1, 19900, 'PAID',      '2026-05-01 09:00', '2026-05-01 09:05'),
 (102, 7, 'b', 20, 2,  4900, 'NEW',       '2026-05-02 10:00', NULL),
 (103, 8, 'a', 10, 2, 18900, 'PAID',      '2026-05-02 11:00', '2026-05-02 11:02'),
 (104, 7, 'c', 10, 1, 19900, 'CANCELLED', '2026-05-03 08:00', NULL),
 (105, 7, 'd', 10, 1, 19900, 'NEW',       '2026-05-03 08:00', NULL);
```

建表和写 SQL 时顺手记住两个工程高频坑：

1. **三值逻辑与 `NOT IN`**：`NULL` 参与比较得到 `UNKNOWN`（不是 `FALSE`）。如果子查询里混入 `NULL`，`WHERE id NOT IN (101, 103, NULL)` 会把所有行全滤掉；判空用 `IS NULL`，反连接优先用 `NOT EXISTS`。
2. **左连接对账与过滤位置**：统计每个 SKU 的库存差额时，右表状态过滤必须放在 `ON` 里而不是 `WHERE` 里，否则无订单的支架（`sku = 30`）会被滤掉：

```sql
SELECT s.sku, s.initial_qty, s.available,
       COALESCE(SUM(o.qty), 0) AS held,
       s.initial_qty - s.available - COALESCE(SUM(o.qty), 0) AS diff
FROM stock AS s
LEFT JOIN orders AS o
  ON o.sku = s.sku AND o.status <> 'CANCELLED'
GROUP BY s.sku, s.initial_qty, s.available
ORDER BY s.sku;
```

## 3. 架构与存储引擎

### 3.1 一条 SQL 的执行流程

MySQL 逻辑架构分为 **Server 层** 和 **存储引擎层** 两部分：

```mermaid
flowchart TD
    sql[客户端 SQL] --> conn[连接器<br/>身份认证 / 连接管理]
    conn --> cache[查询缓存<br/>MySQL 8.0 已彻底移除]
    cache --> parser[分析器<br/>词法 / 语法分析]
    parser --> opt[优化器<br/>选索引 / 定连接顺序]
    opt --> exec[执行器<br/>鉴权 / 调用引擎接口]
    exec --> engine[存储引擎 InnoDB<br/>读写数据页 / 事务 / 锁]
    engine --> result[返回结果]
```

- **Server 层**：连接器、分析器、优化器、执行器，以及所有内置函数、存储过程、触发器、视图和 **binlog**，与存储引擎无关；
- **存储引擎层**：插件式架构，负责数据的实际存储、索引读取、事务与行锁（InnoDB、MyISAM、Memory 等）。

**工程细节**：

- **为什么 MySQL 8.0 移除查询缓存？** 只要表上有任何写入，整张表的查询缓存就会全部失效，写多读少或频繁更新场景下命中率极低，反而增加锁竞争开销；
- **连接与事务绑定**：Java 连接池复用的是物理 TCP 连接，但数据库事务依附于单个会话（连接）。如果一次下单中扣库存和插订单误从不同连接执行，前者回滚无法撤销后者已提交的写入；
- **参数绑定防注入**：使用 `PreparedStatement` 或服务端预处理（`PREPARE ... EXECUTE`）只把 `?` 当作值绑定，避免拼接 SQL 注入；但表名、列名、排序方向不能参数化，必须做白名单校验。

<!--lab:my-pipeline-->

### 3.2 InnoDB vs MyISAM

| 对比项 | InnoDB（默认） | MyISAM |
|---|---|---|
| 事务支持 | 支持（完整 ACID） | 不支持 |
| 锁粒度 | 行级锁（默认）+ 表级锁 | 仅表级锁 |
| 外键 | 支持 | 不支持 |
| 崩溃恢复 | 支持（redo log + doublewrite，crash-safe） | 差，宕机易损坏表 |
| 索引与数据组织 | 聚簇索引（主键叶子节点即整行数据） | 非聚簇索引（数据与索引分文件存放） |
| `COUNT(*)` | 需遍历最小可用索引（多版本并发可见性不同） | 维护了表总行数，无条件查询 O(1) |
| 适用场景 | 绝大多数 OLTP 业务（现代首选） | 仅少量只读/历史归档场景（基本淘汰） |

### 3.3 InnoDB 数据组织

InnoDB 按 **表空间 → 段（Segment）→ 区（Extent，1 MB）→ 页（Page，默认 16 KB）→ 行（Row）** 管理磁盘数据：

- **聚簇存放**：表数据本身就是一棵按主键组织的 B+ 树，叶子节点保存完整行记录；
- **页间双向链表**：同一层的页用双向链表串起来，叶子层构成按主键有序的链表，范围扫描极其高效；
- **行格式**：MySQL 8.0 默认 `DYNAMIC`，变长/大字段（`TEXT`/`BLOB`）可溢出到 off-page 独立页，避免单行撑爆数据页导致 B+ 树退化；
- **自适应哈希索引（AHI）**：InnoDB 自动为 Buffer Pool 中的热点等值查询页构建内存哈希索引（`innodb_adaptive_hash_index` 默认 ON），加速等值定位，但对范围查询无帮助。

### 3.4 InnoDB 内存与刷盘架构

磁盘读写远慢于内存，InnoDB 通过三块关键组件平衡性能与安全：

- **Buffer Pool（缓冲池）**：缓存热点数据页与索引页，生产环境通常设为物理内存的 50%~75%。内部用改进的 **LRU 链表**（分 young/old 两区，默认 old 占 3/8，新读入页先放 old 头部且需停留超过 `innodb_old_blocks_time` 默认 1s 才晋升到 young），防止全表扫描或预读把真正的热点页挤出内存；
- **Change Buffer（写缓冲）**：针对**非唯一二级索引**的增删改，若目标索引页不在 Buffer Pool 中，先缓存变更，等以后该页被读入内存时再 merge，减少随机磁盘 IO（唯一索引必须立刻校验唯一性，无法使用 Change Buffer）；
- **Doublewrite Buffer（双写缓冲）**：操作系统写盘按 4 KB 为单位，而 InnoDB 页是 16 KB，写一半掉电会产生“部分写失效（torn page）”，此时页本身损坏连 redo log 都无法重放。刷脏页前先顺序写一份副本到双写缓冲，崩溃时可先用完整副本修复坏页，再重放 redo log。

<!--lab:my-pool-->

### 3.5 面试怎么答与常见坑

- **问：一条 `UPDATE` 语句的执行流程？**  
  答：连接器鉴权 → 分析器词法/语法分析 → 优化器选索引 → 执行器调 InnoDB 读取并更新内存页（同时写 undo log）→ 进入两阶段提交：写 redo log（prepare）→ Server 层写 binlog → redo log 提交（commit）→ 返回成功。
- **问：InnoDB 的 Buffer Pool 如何防止全表扫描污染缓存？**  
  答：LRU 拆成 young（热区）和 old（冷区），新页先进入 old 区头部，只有停留超过阈值（默认 1 秒）后再次被访问才移到 young 区；一次性全表扫描的页很快就会在 old 区被淘汰，不会把热点页顶掉。
- **常见坑**：`information_schema.tables` 里的 `table_rows` 只是采样估算值，不能当精确财务行数用；`SHOW INDEX` 里的 `Cardinality` 也是估算基数，统计过期时需 `ANALYZE TABLE` 刷新。

## 4. 索引与 B+ 树

索引是 MySQL 面试第一高频考点。把 B+ 树的物理结构吃透，最左前缀、回表、覆盖索引、索引失效全都能直接推出来，不需要死背。

### 4.1 为什么 MySQL 用 B+ 树

```mermaid
flowchart TD
    root["根节点（仅存键 + 页指针）"]
    root --> n1["内部节点（仅存键 + 页指针）"]
    root --> n2["内部节点（仅存键 + 页指针）"]
    n1 --> l1["叶子页 1（键 + 数据）"]
    n1 --> l2["叶子页 2（键 + 数据）"]
    n2 --> l3["叶子页 3（键 + 数据）"]
    l1 <--> l2
    l2 <--> l3
```

| 索引结构 | 核心特点 | 为什么 InnoDB 选/不选 |
|---|---|---|
| **B+ 树** | 非叶子节点只存键和指针；叶子节点存数据且用双向链表相连 | **首选**：单页扇出极大、树极矮（IO 次数少）；叶子链表天然支持范围查询与有序遍历 |
| **B 树** | 非叶子节点也存整行数据 | 同等页大小下非叶子能放的键少得多，树更高、磁盘 IO 更多；范围查询需中序回溯 |
| **哈希表** | 等值查询 O(1) | 不支持范围查询（`>`/`<`/`BETWEEN`）、不支持 `ORDER BY` 排序、不支持最左前缀匹配 |

<!--lab:my-seek-->

### 4.2 页内查找、树高估算与页分裂

#### 页内查找：页目录 + 二分

每张 16 KB 数据页内部，行记录按主键值组成单向链表。为了不在页内从头遍历，InnoDB 把有序记录每 4~8 条分成一组，将每组最大记录的偏移量放进**页目录（Page Directory）**的槽（Slot）里。页内查找先在槽数组上做**二分查找**定位分组，再在组内链表顺序比较几条即可。

<!--lab:my-directory-->

#### 手算 B+ 树高度（高频推导题）

假设 InnoDB 页大小 16 KB，主键为 `BIGINT`（8 B），页指针为 6 B，则非叶子节点每个索引项约 **14 B**：

- 单页非叶子节点扇出 ≈ `16384 B / 14 B ≈ 1170` 个键；
- 若单行数据宽 100 B，单页叶子节点可存约 **160 行**；
- 由此推算不同树高能承载的数据量：

```text
树高 1（根即叶子）  → 160 行
树高 2（根 + 叶子） → 1170 × 160 ≈ 18.7 万行
树高 3              → 1170² × 160 ≈ 2.2 亿行
树高 4              → 1170³ × 160 ≈ 2560 亿行
```

所以千万级甚至上亿级表，B+ 树高通常只有 **3~4 层**，一次主键查询最多 3~4 次磁盘 IO（且根节点与上层节点常驻 Buffer Pool，实际往往只需 1~2 次甚至 0 次磁盘 IO）。

**变形追问**：
- 如果单行宽变成 **1 KB**（每页仅 16 行），树高 3 只能扛 `1170² × 16 ≈ 2200 万` 行，少了一个数量级——这就是大字段要做垂直拆表的原因；
- 如果主键用 **UUID（36 字节字符串）**，非叶子单页扇出从 1170 暴跌到约 390，树更容易长高，而且所有二级索引叶子都要存一份更长的主键，存储成倍膨胀。

<!--lab:my-height-->

#### 页分裂与为什么推荐趋势递增主键

当向一个已满的叶子页中间插入记录时，InnoDB 必须新申请一页，将原页约一半记录搬过去，并向父节点插入新的分隔键——这就是**页分裂**。页分裂不仅带来额外 IO 和数据挪动，还会留下大量半空页（页利用率下降）。使用自增 `BIGINT` 或趋势递增的雪花 ID 作为主键，新记录总是顺序追加到最右叶子页末尾，极大减少随机页分裂。

<!--lab:my-split-->

### 4.3 聚簇索引、二级索引、回表与覆盖索引

| 索引类型 | 叶子节点存什么 | 特点 |
|---|---|---|
| **聚簇索引（主键索引）** | 完整行记录 | 每张表有且仅有一棵；若未显式定义主键，InnoDB 会选第一个非空唯一索引，否则自动生成 6 字节隐藏 `DB_ROW_ID` |
| **二级索引（普通/唯一/联合索引）** | 索引列值 + 主键值 | 可建多棵；查询不在索引里的列时，必须拿主键再去查聚簇索引 |

- **回表**：先查二级索引拿到主键，再回聚簇索引取完整行（多一次 B+ 树查找）；
- **覆盖索引**：`SELECT` 所需的所有列都已包含在当前二级索引（含叶子自带的主键列）中，**完全不需要回表**，`EXPLAIN` 的 `Extra` 列显示 `Using index`。

```sql
-- orders 表已有联合索引 ix_feed(user_id, created_at, id, status)
-- 覆盖索引：所需列全在 ix_feed 中，Extra 出现 Using index，免回表
EXPLAIN SELECT id, created_at, status FROM orders WHERE user_id = 7;

-- 需要回表：price_cent 不在 ix_feed 中，需按 id 回聚簇索引取整行
EXPLAIN SELECT id, created_at, price_cent FROM orders WHERE user_id = 7;
```

<!--lab:my-cover-->

### 4.4 最左前缀原则与联合索引设计

联合索引 `(a, b, c)` 在 B+ 树里先按 `a` 排，`a` 相同再按 `b` 排，`b` 相同再按 `c` 排。因此查询必须**从最左列开始连续匹配，跳过中间列或遇到范围查询（`>`、`<`、`BETWEEN`）后，后面的列无法再用于有序定位**：

```text
WHERE a = 1                      → 用到 a
WHERE a = 1 AND b = 2            → 用到 a, b
WHERE a = 1 AND b = 2 AND c = 3  → 全命中（WHERE 书写顺序无关，优化器会重排）
WHERE b = 2                      → 无法走索引（跳过最左列 a）
WHERE a = 1 AND c = 3            → 只用到 a 定位（跳过 b，c 只能过滤）
WHERE a > 1 AND b = 2            → 只用到 a 范围扫描（b 无法定位，但可走 ICP 过滤）
```

**什么时候建索引 / 不建索引**：
- **该建**：高频 `WHERE`、`ORDER BY`、`GROUP BY`、`JOIN` 关联列；区分度高（基数大）的列；高频查询凑成覆盖索引；联合索引把等值列和区分度高的列放前面，范围列放后面；
- **不该建**：频繁更新的列（维护成本高）；区分度极低的列（如性别、布尔标记）；冗余索引（已有 `(a, b)` 再单独建 `(a)`）；极小表。

<!--lab:my-prefix-->

### 4.5 索引下推（ICP）

MySQL 5.6 引入**索引下推（Index Condition Pushdown, ICP）**：当联合索引遇到范围条件（或模糊前缀）导致后续索引列无法用于定位时，InnoDB 会先在**二级索引层**直接判断后续索引列的条件，只对通过过滤的记录回表，大幅减少无效回表次数。

```sql
-- 联合索引 ix_feed(user_id, created_at, id, status)
-- 无 ICP：按 user_id=7 AND created_at>'2026-05-01' 把全部记录回表，再由 Server 层过滤 status='NEW'
-- 有 ICP：在二级索引里先筛掉 status<>'NEW' 的项，只对命中的行回表取 price_cent
EXPLAIN SELECT id, price_cent FROM orders
WHERE user_id = 7 AND created_at > '2026-05-01' AND status = 'NEW';
```

`EXPLAIN` 的 `Extra` 列出现 `Using index condition` 即表示启用了 ICP。区分清楚：**覆盖索引是彻底不回表，ICP 仍要回表但显著减少回表次数**。

<!--lab:my-icp-->

### 4.6 索引失效的 6 个常见场景

1. **对索引列做函数或算术运算**：如 `WHERE YEAR(created_at) = 2026`、`WHERE id + 1 = 102`。改写为范围查询 `created_at >= '2026-01-01' AND created_at < '2027-01-01'` 或把运算移到常量一侧；
2. **隐式类型转换（作用在索引列上）**：如 `request_id` 是 `VARCHAR`，却写 `WHERE request_id = 123`。MySQL 会把字符串列隐式 `CAST` 成数字再比较，相当于对索引列套了函数，索引失效！  
   *双向口诀*：看转换作用在谁身上——`WHERE id = '101'`（数字列比字符串常量）是常量被转成数字，**不失效**；`WHERE phone = 13800138000`（字符串列比数字常量）是索引列被转成数字，**失效**；
3. **模糊查询前缀通配**：`LIKE '%abc'` 失效，`LIKE 'abc%'` 可走索引范围扫描；
4. **违背最左前缀**：跳过联合索引最左列；
5. **`OR` 连接了未建索引的列**：`WHERE user_id = 7 OR price_cent = 19900`（`price_cent` 无索引时往往退化为全表扫描）；
6. **优化器评估全表扫描更快**：表行数很少，或条件匹配了表里很大比例的数据（如回表成本高于顺序扫聚簇索引）。

### 4.7 面试怎么答与常见坑

- **问：为什么 MySQL 用 B+ 树而不是红黑树/B 树/哈希？**  
  答：红黑树是二叉树，千万级数据树高超过 20 层，磁盘 IO 太多；B 树非叶子存数据导致扇出小、树更高且不利于范围扫描；哈希不支持范围和排序；B+ 树非叶子只存键、扇出大、3~4 层扛上亿行，叶子双向链表天然适合范围查询。
- **问：联合索引 `(a, b)` 执行 `WHERE b = 2 AND a = 1` 能走索引吗？**  
  答：能。MySQL 优化器会自动调整 `AND` 条件顺序，按 `(a, b)` 匹配。
- **常见坑**：误以为“建了联合索引就不用回表”——只有查询列全部落在索引（含主键）中才是覆盖索引，一旦 `SELECT *` 仍需回表。

## 5. 事务与 ACID

事务把一组数据库读写打包成不可分割的逻辑单元，保证并发与崩溃场景下的数据正确性。

### 5.1 ACID 四特性与底层保证

| 特性 | 含义 | InnoDB 底层保证 |
|---|---|---|
| **原子性（Atomicity）** | 事务内操作要么全成功，要么全回滚 | **undo log**（记录反向操作） |
| **一致性（Consistency）** | 事务前后数据满足所有约束与业务不变量 | 数据库约束（主键/唯一键/外键/`CHECK`）+ A/I/D + 应用逻辑共同保证 |
| **隔离性（Isolation）** | 并发执行的事务互不干扰 | **锁机制 + MVCC** |
| **持久性（Durability）** | 事务一旦提交，即使立刻宕机修改也不丢 | **redo log**（WAL 先写日志再刷数据页） |

以订单扣库存并写订单为例：

```sql
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND available >= 1;
INSERT INTO orders (id, user_id, request_id, sku, qty, price_cent, status, created_at)
VALUES (106, 7, 'e', 10, 1, 19900, 'NEW', UTC_TIMESTAMP(6));
COMMIT; -- 任一步失败或受影响行数为 0 时必须 ROLLBACK
```

<!--lab:my-transfer-->

### 5.2 为什么需要 undo log 和 redo log（WAL）

- **undo log（回滚日志）**：记录“改之前的数据长什么样”，事务回滚时按 undo log 逆序还原，保证**原子性**；同时多个旧版本串成版本链，支撑 **MVCC**；
- **redo log（重做日志）**：采用 **WAL（Write-Ahead Logging，预写日志）** 思想。事务提交时只需把“某页某偏移量改成了什么”顺序追加刷盘到 redo log，脏页留在 Buffer Pool 由后台异步刷盘。这样把随机写数据页变成顺序写日志，既保证**持久性**，又大幅提升写入吞吐。

### 5.3 并发扣库存与幂等下单（工程实战）

单靠“包在事务里”并不能防超卖。如果两个请求先各自 `SELECT available` 看到 2，各自在 Java 内存里减 1 再 `UPDATE stock SET available = 1`，就会发生**丢失更新**（卖了两件只扣了一件）。

工程上标准写法是**带条件的原子更新 + 唯一键防重**：

```sql
-- 1. 原子条件扣减：由行锁串行化同一 SKU 的更新，避免读旧值覆盖
UPDATE stock
SET available = available - 2, ver = ver + 1
WHERE sku = 10 AND available >= 2;
-- 应用检查 ROW_COUNT()：为 0 说明库存不足，立刻 ROLLBACK 返回售罄

-- 2. 写入订单：依赖 UNIQUE KEY uq_request(user_id, request_id) 拦截重复重试
INSERT INTO orders (id, user_id, request_id, sku, qty, price_cent, status, created_at)
VALUES (106, 7, 'e', 10, 2, 19900, 'NEW', UTC_TIMESTAMP(6));
```

**极易踩的坑——事务内单条语句报错时的回滚范围**：

- **唯一键冲突（错误 1062）**：InnoDB 默认只回滚**当前这一条失败的语句**，不会自动回滚整个事务！如果代码捕获了 `DuplicateKeyException` 却继续 `COMMIT`，前面已经执行成功的 `UPDATE stock` 会被提交，导致订单没多插、库存却白白少了一件；
- **锁等待超时（错误 1205）**：默认同样只回滚当前语句（除非开启 `innodb_rollback_on_timeout`），应用层必须显式 `ROLLBACK` 整个事务；
- **死锁（错误 1213）**：InnoDB 会自动回滚代价较小的**整个事务**，应用层捕获后按业务幂等逻辑重试。

<!--lab:my-stock-->

### 5.4 面试怎么答与常见坑

- **问：ACID 分别由什么保证？**  
  答：原子性靠 undo log，持久性靠 redo log（WAL），隔离性靠锁 + MVCC，一致性是最终目标，由前三者加上表约束和应用逻辑共同保障。
- **问：为什么不要在数据库事务里调用远程 HTTP/RPC 接口？**  
  答：外部调用耗时长且不可控，会让事务一直占用数据库连接和行锁，极易拖垮连接池或引发大面积锁等待；应把外部交互移出事务，配合本地消息表/状态机补偿。
- **常见坑**：在事务中执行 `ALTER TABLE`、`TRUNCATE TABLE`、`CREATE INDEX` 等 DDL 会触发**隐式提交（Implicit Commit）**，把前面未提交的 DML 直接提交掉，无法回滚。

## 6. 并发问题与隔离级别

多个事务并发读写同一批数据时，隔离级别决定了“愿意牺牲多少并发度来换取多强的数据一致性”。

### 6.1 三类读问题与丢失更新

| 并发问题 | 现象定义 | 典型场景 |
|---|---|---|
| **脏读（Dirty Read）** | 读到了其他事务**尚未提交**的数据 | 事务 A 改库存未提交，事务 B 读到了新值，随后 A 回滚，B 拿到的是从未生效的脏数据 |
| **不可重复读（Non-Repeatable Read）** | 同一事务内两次读取**同一行**，结果不一致 | 事务 B 两次读 `sku=10` 库存，中间事务 A 修改并提交了该行 |
| **幻读（Phantom Read）** | 同一事务内按相同条件两次查询，**结果集行数发生变化** | 事务 B 两次查用户 7 的订单，中间事务 A 新插了一笔订单并提交 |

**第四类问题——丢失更新（Lost Update）**：两个事务都读到库存 2，各自在内存里减 1 再写回 1，后写覆盖先写。它不在三类读问题里，只调高隔离级别挡不住“先快照读再无条件写”，必须靠**条件原子更新**（`SET available = available - 1 WHERE available >= 1`）、**乐观锁版本号**（`WHERE ver = 旧值`）或 **`SELECT ... FOR UPDATE`** 悲观锁解决。

### 6.2 四个隔离级别对比

| 隔离级别 | 脏读 | 不可重复读 | 幻读 |
|---|---|---|---|
| **READ UNCOMMITTED（读未提交）** | 可能 | 可能 | 可能 |
| **READ COMMITTED（读已提交，RC）** | 解决 | 可能 | 可能 |
| **REPEATABLE READ（可重复读，RR，MySQL 默认）** | 解决 | 解决 | 快照读靠固定 ReadView 避免；当前读在索引范围上靠间隙锁/临键锁防止并发插入 |
| **SERIALIZABLE（串行化）** | 解决 | 解决 | 解决（读写都加锁，并发度最低） |

**高频追问：为什么 MySQL 默认是 RR，而很多互联网公司线上改成 RC？**

- **默认 RR 的历史原因**：早期 MySQL 默认 `statement` 格式 binlog（记录原始 SQL），在 RC 下主从重放可能出现数据不一致，RR 配合间隙锁才能保证 statement 主从一致；
- **线上常选 RC + row 的原因**：MySQL 8.0 默认已是 `row` 格式 binlog（记录每行真实变更），RC 下主从完全安全；同时 RC 基本不加间隙锁（除唯一键/外键冲突检查），大幅降低死锁概率、提升高并发写入吞吐，代价是业务需接受同一事务内可能读到别人新提交的数据。

<!--lab:my-isolation-->

### 6.3 快照读 vs 当前读与幻读边界

理解 InnoDB 的 RR 必须严格区分两种读：

| 读取类型 | 对应 SQL | 是否加锁 | 读到什么数据 |
|---|---|---|---|
| **快照读（Consistent Read）** | 普通 `SELECT ...` | 不加锁 | 基于 MVCC ReadView 的历史快照 |
| **当前读（Locking Read）** | `SELECT ... FOR UPDATE` / `FOR SHARE`、`UPDATE`、`DELETE`、`INSERT` | 加行锁（RR 范围条件下可能加间隙/临键锁） | 最新已提交的数据 |

**为什么在 MySQL RR 下“教材式幻读”很难复现，但又不是绝对没有？**

- 如果事务内全是普通 `SELECT`（快照读），InnoDB 复用第一次读生成的 ReadView，别人新插并提交的行永远不可见，所以看起来没有幻读；
- 如果事务内先普通 `SELECT`（看不见新行），随后又对同一范围执行当前读 `UPDATE` 或 `SELECT ... FOR UPDATE`，当前读会看到其他事务已提交的新行（甚至改掉它的 `trx_id` 变成自己可见），此时再普通 `SELECT` 就会多出那一行——这就是 RR 下**混用快照读与当前读**引发的幻读现象；
- 同样地，两个事务各自先快照读判断“订单不存在”再直接 `INSERT`，若无唯一键约束就会真的重复插入两行；工程上防重必须靠**唯一索引**或 **`FOR UPDATE`** 串行化。

<!--lab:my-phantom-->

### 6.4 面试怎么答与常见坑

- **问：MySQL 的 RR 彻底解决幻读了吗？**  
  答：在纯快照读场景下，RR 靠固定 ReadView 避免了幻读；在纯当前读场景下，RR 靠临键锁（记录锁 + 间隙锁）阻止其他事务向范围内插入新行，也避免了幻读。但如果同一事务里先快照读、再执行当前读更新（修改了别的新提交行），后续快照读就会看到“多出来的行”。所以严谨说法是“很大程度上解决了幻读，但混用快照读和当前读时仍会出现”。
- **常见坑**：以为 `START TRANSACTION;` 一执行就创建了快照——默认并不会，而是等到**第一条普通 `SELECT` 语句**执行时才创建 ReadView；若想在开启事务那一刻立刻固定快照，需显式写 `START TRANSACTION WITH CONSISTENT SNAPSHOT;`。

## 7. MVCC 原理

MVCC（Multi-Version Concurrency Control，多版本并发控制）让普通 `SELECT` 无需加锁就能读到一致性快照，实现“读不阻塞写、写不阻塞读”，是 RC 和 RR 隔离级别的底层基石。

### 7.1 隐藏列与 undo log 版本链

InnoDB 在聚簇索引的每一行记录后面，都维护了隐藏字段：

| 隐藏列 | 字节数 | 作用 |
|---|---|---|
| `DB_TRX_ID` | 6 B | 最近一次插入或修改该行的事务 ID（全局单调递增） |
| `DB_ROLL_PTR` | 7 B | 回滚指针，指向 undo log 中该行的上一个历史版本 |
| `DB_ROW_ID` | 6 B | 隐藏自增主键（仅当表没有主键且没有非空唯一索引时生成） |

每次 `UPDATE` 不会直接抹掉旧数据，而是把旧值写入 undo log，并让当前行的 `DB_ROLL_PTR` 指向旧版本，从而串成一条从新到旧的**版本链**：

```text
当前行 (v3, trx_id=101) ─(roll_ptr)─▶ undo (v2, trx_id=102) ─(roll_ptr)─▶ undo (v1, trx_id=100)
```

```mermaid
flowchart LR
    cur["聚簇索引当前行<br/>available=0, trx_id=101"] --> u2["undo 版本 v2<br/>available=1, trx_id=102"]
    u2 --> u1["undo 版本 v1<br/>available=2, trx_id=100"]
```

### 7.2 ReadView 与可见性判断规则

当事务执行快照读时，InnoDB 会生成一个 **ReadView（读视图）**，记录当前瞬间的事务活跃状态：

| 字段 | 含义 |
|---|---|
| `m_ids` | 生成 ReadView 时，系统中所有**活跃（已开启未提交）**的读写事务 ID 集合 |
| `min_trx_id` | `m_ids` 中的最小事务 ID（低水位） |
| `max_trx_id` | 生成 ReadView 时，系统下一个将要分配的事务 ID（高水位，不是 `m_ids` 最大值） |
| `creator_trx_id` | 创建这个 ReadView 的事务自身的 ID（纯只读事务为 0） |

拿到一行记录后，InnoDB 取出其 `trx_id`，按下面 5 条规则依次判断可见性：

1. `trx_id == creator_trx_id`：是自己改的 → **可见**；
2. `trx_id < min_trx_id`：生成 ReadView 前就已提交 → **可见**；
3. `trx_id >= max_trx_id`：生成 ReadView 之后才开启的未来事务 → **不可见**；
4. `min_trx_id <= trx_id < max_trx_id` 且 `trx_id ∈ m_ids`：生成时还未提交 → **不可见**；
5. `min_trx_id <= trx_id < max_trx_id` 且 `trx_id ∉ m_ids`：生成时已经提交 → **可见**。

如果当前版本不可见，就顺着 `DB_ROLL_PTR` 指针去 undo log 找上一个版本重复判断，直到找到第一个可见版本（或到达链尾返回空）。

**手算示例**：假设 T0（100）已提交写入 v1；T2（102）已提交写入 v2；T1（101）未提交写入 v3。此时 T3（103）执行快照读，生成 ReadView：`m_ids = [101, 103]`，`min_trx_id = 101`，`max_trx_id = 104`，`creator_trx_id = 103`。
- 检查 v3（`trx_id = 101`）：落在 `[101, 104)` 且在 `m_ids` 中 → **不可见**，顺着回滚指针找下一版；
- 检查 v2（`trx_id = 102`）：落在 `[101, 104)` 且不在 `m_ids` 中（已提交）→ **可见**，最终返回 v2。

*面试画图注意*：由于写同一行要拿排他行锁，一个未提交事务不可能在版本链上被另一个事务夹在中间（如 `T1 → T2 → T1` 物理上不可能，T1 第二次写会被 T2 阻塞）。

<!--lab:my-view-->

<!--demo:ReadView版本链可视化.html-->

### 7.3 RC 与 RR 的底层差异

RC 和 RR 使用完全相同的版本链与 ReadView 判断规则，唯一的区别在于 **ReadView 的生成时机**：

| 隔离级别 | ReadView 生成时机 | 效果 |
|---|---|---|
| **READ COMMITTED（RC）** | **每次 `SELECT`** 都重新生成一个新的 ReadView | 每次都能看到别人刚刚提交的最新版本 → 可能不可重复读 |
| **REPEATABLE READ（RR）** | **事务第一次 `SELECT`** 时生成，之后全程复用 | 整个事务期间看到的始终是同一份快照 → 可重复读 |

**undo log 何时清理？** 后台 **purge 线程** 负责回收过期版本。只要系统中还有任何一个长事务的 ReadView 可能需要访问某个旧版本，它及之后的 undo log 就不能被清理——这就是**长事务会导致 undo 表空间暴涨、查询顺着超长版本链变慢**的根本原因。

<!--lab:my-chain-->

### 7.4 MVCC 的边界与面试怎么答

- **问：一句话讲清 MVCC 的原理？**  
  答：每行记录通过隐藏列 `DB_TRX_ID` 和 `DB_ROLL_PTR` 串起 undo log 版本链；事务快照读时生成 ReadView 记录活跃事务列表和高低水位，沿版本链找到第一个对自己可见的版本；RC 每次查询重建 ReadView，RR 首次查询后复用。
- **问：二级索引有隐藏列吗？覆盖索引怎么走 MVCC？**  
  答：二级索引页里没有 `DB_TRX_ID` 和 `DB_ROLL_PTR`，但二级索引页头保存了该页最近一次修改的 `PAGE_MAX_TRX_ID`。如果 `PAGE_MAX_TRX_ID < ReadView.min_trx_id`，说明整页所有记录在快照前都已提交，可以直接走覆盖索引返回；否则必须回表查聚簇索引的版本链做精确判断。
- **常见坑**：MVCC 只服务于**快照读**；`UPDATE`/`DELETE`/`SELECT ... FOR UPDATE` 都是当前读，直接读最新已提交版本并加锁，不走 ReadView 历史版本。

## 8. 锁机制

MVCC 解决了“读写并发”，而“写写并发”以及当前读防幻读要靠锁来保证。面试最爱考行锁分类、间隙锁边界和死锁排查。

### 8.1 锁的粒度与元数据锁（MDL）

| 锁类型 | 锁定范围 | 说明与常见场景 |
|---|---|---|
| **全局锁** | 整个实例只读 | `FLUSH TABLES WITH READ LOCK`（FTWRL），用于逻辑备份；InnoDB 配合 `mysqldump --single-transaction` 可靠一致性快照避免长时间锁库 |
| **表锁** | 整张表 | `LOCK TABLES ... READ/WRITE`，MyISAM 常用；InnoDB 尽量避免显式表锁 |
| **元数据锁（MDL）** | 表结构元数据 | 自动加锁：DML（增删改查）加 **MDL 读锁**，DDL（改表结构）加 **MDL 写锁**。**经典线上故障**：一个长事务持有 MDL 读锁未提交，此时执行 `ALTER TABLE` 申请 MDL 写锁被阻塞，随后所有新的 DML 都会排在 MDL 写锁后面全部卡死！生产大表改表需用 `pt-online-schema-change` 或 `gh-ost` |
| **意向锁（IS / IX）** | 表级标记 | 事务在加行级 S/X 锁前，InnoDB 自动先在表级加意向共享锁（IS）/意向排他锁（IX）。作用是让后续表锁请求 O(1) 判断冲突，不用逐行扫描检查有没有行锁 |
| **行锁** | 索引记录（及间隙） | InnoDB 核心并发武器，锁粒度最细 |

<!--lab:my-intent-->

### 8.2 InnoDB 行锁：记录锁、间隙锁与临键锁

行锁按读写互斥分为 **共享锁（S 锁）** 和 **排他锁（X 锁）**：S 与 S 兼容，X 与 S、X 均冲突。按锁定范围分为三种：

| 行锁形态 | 锁住什么 | 作用 |
|---|---|---|
| **记录锁（Record Lock）** | 单条索引记录 | 防止其他事务修改或删除这一行 |
| **间隙锁（Gap Lock）** | 索引记录之间的开区间 `(a, b)`（不含记录本身） | **防止其他事务向间隙内插入新行**，解决 RR 下当前读幻读。注意：两个事务可以同时持有同一间隙的间隙锁（间隙锁彼此兼容，只拦插入意向锁） |
| **临键锁（Next-Key Lock）** | 记录锁 + 前向间隙锁，左开右闭区间 `(a, b]` | InnoDB 在 RR 级别下默认的行锁加锁单位 |

**InnoDB 行锁加锁核心规律（RR 级别）**：
- **加锁对象是索引项，不是“表行”本身**：如果 `WHERE` 条件没走索引，InnoDB 会扫描整棵聚簇索引树，对沿途大量记录及间隙加锁，表现上像锁了整张表，严重阻塞并发；
- **唯一索引等值命中**：如 `stock` 表主键 `sku = 10` 存在，临键锁退化为单条**记录锁**；
- **唯一索引等值未命中**：如查询 `sku = 15 FOR UPDATE`（相邻主键是 10 和 20），临键锁退化为**间隙锁 `(10, 20)`**，此时另一事务插入 `sku = 16` 会被阻塞；
- **普通索引或范围查询**：会对命中的索引记录及其相邻间隙加临键锁/间隙锁，防止范围里插入幻影行。

**悲观锁 vs 乐观锁**：
- **悲观锁**：假设冲突频繁，直接 `SELECT ... FOR UPDATE` 加排他行锁，适合热点行高冲突写；
- **乐观锁**：假设冲突少，不加长锁，通过版本号做 CAS 更新：`UPDATE stock SET available = available - 1, ver = ver + 1 WHERE sku = 10 AND ver = 5`，若 `ROW_COUNT() = 0` 说明被别人改过，应用层重试。

<!--lab:my-interval-->

### 8.3 死锁：成因、检测、排查与预防

两个事务各自持有对方需要的锁，形成循环等待：

```sql
-- 事务 A 先锁 sku=10，再等 sku=20
START TRANSACTION;
UPDATE stock SET available = available - 1 WHERE sku = 10;
UPDATE stock SET available = available - 1 WHERE sku = 20;

-- 事务 B 先锁 sku=20，再等 sku=10（与 A 交叉执行即触发死锁 1213）
START TRANSACTION;
UPDATE stock SET available = available - 1 WHERE sku = 20;
UPDATE stock SET available = available - 1 WHERE sku = 10;
```

**InnoDB 的处理机制**：
1. **死锁检测（`innodb_deadlock_detect = ON`）**：通过等待图（Wait-for Graph）主动检测成环，自动回滚**代价较小（修改行数/undo 量更少）**的事务，返回错误 `1213 (Deadlock found)`，另一事务继续执行。单热点行超高并发时检测本身有 O(n²) CPU 开销，极端场景可关闭检测改靠超时兜底；
2. **锁等待超时（`innodb_lock_wait_timeout`，默认 50 秒）**：兜底机制，超时报 `1205`；
3. **排查手段**：执行 `SHOW ENGINE INNODB STATUS\G` 查看 `LATEST DETECTED DEADLOCK` 段，结合 `performance_schema.data_locks` 与 `data_lock_waits` 定位持锁和等待的 SQL；
4. **4 条预防原则**：
   - **固定加锁顺序**（如多商品下单统一按 `sku` 升序加锁，破坏成环条件）；
   - **尽量走索引**，缩小加锁范围；
   - **拆小事务**，减少持锁时间，不在事务里做外部 RPC；
   - 允许业务接受不可重复读时，将隔离级别改为 **RC**，大幅减少间隙锁导致的死锁（经典间隙锁死锁：两事务都先查不存在的键拿到同一间隙锁，再各自往里 `INSERT` 互相阻塞）。

<!--lab:my-cycle-->

### 8.4 面试怎么答与常见坑

- **问：InnoDB 的行锁锁的是什么？没索引会升级成表锁吗？**  
  答：行锁锁的是**索引记录**（聚簇索引或二级索引项）。没有合适索引时，InnoDB 仍是在聚簇索引层面逐条给扫描到的记录和间隙加锁，导致严重阻塞，效果类似表锁，但底层并不是把行锁“升级”成了表锁。
- **问：间隙锁之间会冲突吗？**  
  答：不会。间隙锁只与**插入意向锁（Insert Intention Lock）**冲突，目的是防止插入新行，因此两个事务可以同时持有同一间隙的间隙锁——也正因如此，它们接着都往这个间隙里 `INSERT` 时极易触发死锁。
- **常见坑**：排查线上阻塞时把“单纯的锁等待（A 等 B，B 卡在外部 RPC 未提交）”误当成死锁。死锁必须形成等待环，单向等待应优先查持锁长事务（`information_schema.innodb_trx`）。

## 9. 日志体系：binlog、redo log、undo log

三大日志是 MySQL 实现事务持久性、原子性、崩溃恢复和主从复制的底座。

### 9.1 三大日志核心对比

| 维度 | redo log（重做日志） | undo log（回滚日志） | binlog（归档日志） |
|---|---|---|---|
| **所属层级** | InnoDB 引擎层 | InnoDB 引擎层 | Server 层（所有引擎共用） |
| **日志类型** | **物理日志**（记录某页某偏移改了什么） | **逻辑日志**（记录反向操作） | **逻辑日志**（记录 SQL 原文或行变更前后值） |
| **写入方式** | 固定大小、**循环写**（写满推进 checkpoint） | 随事务写入，过期由 purge 回收 | **追加写**（写满切换新文件，可长期归档） |
| **核心作用** | 崩溃恢复（crash-safe）、保证持久性 | 事务回滚（原子性）、MVCC 版本链 | 主从复制、按时间点恢复（PITR） |

**binlog 三种格式**：
- `STATEMENT`：记录原始 SQL，体积小，但含 `UUID()`、`NOW()`、`LIMIT` 等函数时主从重放结果可能不一致；
- `ROW`（**MySQL 8.0 默认**）：记录每一行修改前后的具体数据，主从绝对一致，但批量更新大表时日志体积较大；
- `MIXED`：一般语句用 statement，遇到不确定函数自动切 row。

### 9.2 WAL、刷盘策略与“双 1”配置

InnoDB 采用 WAL（先写日志再刷数据页）。日志写入先经过内存缓冲区，刷盘时机由两个核心参数控制：

- **`innodb_flush_log_at_trx_commit`**（控制 redo log）：
  - `0`：每秒后台刷一次盘，MySQL 进程崩溃最多丢 1 秒数据；
  - `1`（**默认，最安全**）：每次事务提交都将 redo log 刷到磁盘，配合 **group commit（组提交）** 自动合并并发事务的 fsync，兼顾安全与性能；
  - `2`：每次提交只写到操作系统 Page Cache，每秒刷盘一次，MySQL 挂了不丢但整机掉电最多丢 1 秒数据。
- **`sync_binlog`**（控制 binlog）：
  - `0`：由操作系统决定何时刷盘；
  - `1`（**默认，最安全**）：每次提交都 fsync binlog；
  - `N`（N > 1）：每积累 N 次提交刷一次盘。

生产核心交易库通常配置 **“双 1”**（`innodb_flush_log_at_trx_commit = 1` 且 `sync_binlog = 1`），保证任意时刻宕机已提交事务零丢失。

<!--lab:my-wal-->

### 9.3 两阶段提交与崩溃恢复

因为 redo log（引擎层）和 binlog（Server 层）是两份独立日志，如果先写完一个再写另一个，中间宕机就会导致**主库恢复出来的数据与 binlog（从库或恢复备份）不一致**。InnoDB 用**两阶段提交（2PC）**把两者用同一个事务编号 **XID** 绑定在一起：

```mermaid
flowchart LR
    A[执行 UPDATE<br/>写 undo / 改内存页] --> B[redo log prepare<br/>写入 XID 并刷盘]
    B --> C[Server 层写 binlog<br/>写入 XID_EVENT 并刷盘]
    C --> D[redo log commit<br/>标记提交]
    D --> E[返回客户端成功]
```

**逐崩溃点恢复裁决表**：

| 崩溃时刻 | redo log 状态 | binlog 状态 | 重启恢复行为 |
|---|---|---|---|
| 时刻 1：prepare 之前 | 无 | 无 | 直接回滚，主从均无此事务 |
| 时刻 2：prepare 后、binlog 写完前 | `prepare`（含 XID） | 缺失或不完整 | binlog 不完整 → **回滚**，主从均无此事务 |
| 时刻 3：binlog 写完后、commit 前 | `prepare`（含 XID） | **完整**（含 `XID_EVENT`） | 用 XID 核对一致 → **自动补提交**，主从均有此事务 |
| 时刻 4：commit 之后 | `commit` | 完整 | 事务已提交，正常重放生效 |

**关键辨析**：这是 MySQL **单机内部**对齐 redo log 与 binlog 的两阶段提交，与分布式事务中跨多个微服务的 2PC/XA 不是一回事，面试不要混答。

崩溃重启时，InnoDB 先重放已提交的 redo log（前滚），再根据 undo log 回滚未提交的事务（撤销），确保磁盘数据页回到完全一致的状态。

<!--lab:my-xid-->

<!--lab:my-replay-->

### 9.4 主从复制与复制延迟

MySQL 默认采用**异步复制**，由三个线程协作完成：
1. 主库 **binlog dump 线程**：读取主库 binlog 发送给从库；
2. 从库 **IO 线程**：接收 binlog 写入本地 **relay log（中继日志）**；
3. 从库 **SQL 线程**：读取并重放 relay log 中的变更到从库数据表。

**GTID（全局事务标识符）** 为每笔事务分配全局唯一 ID，主从切换或断点续传时不再需要手工算 binlog 文件名和偏移量。

**为什么会出现主从延迟？怎么缓解？**
- **成因**：主库并发写入，从库重放能力跟不上（大事务、表无主键导致 row 模式全表找行、从库本身读负载过重）；
- **缓解**：开启多线程并行复制（基于 `WRITESET` / `LOGICAL_CLOCK`）、拆小大事务、所有表必须有主键；
- **读写分离的“写后读”坑**：刚下单成功立刻去从库查订单列表，可能因为几百毫秒延迟查不到。强一致读场景（如刚支付完查订单状态）应**强制路由主库**，或等待从库回放到目标 GTID 后再开启新事务读取。

<!--lab:my-lag-->

### 9.5 面试怎么答与常见坑

- **问：为什么有了 redo log 还需要 binlog？**  
  答：redo log 是 InnoDB 特有的物理循环写日志，空间有限会被覆盖，只负责单机崩溃恢复；binlog 是 Server 层全引擎通用的逻辑追加写日志，负责主从复制和任意时间点全量归档恢复，两者职责互补。
- **问：只有 binlog 能做到 crash-safe 吗？**  
  答：不能。binlog 没有记录哪些脏页已刷盘、哪些没刷盘（没有 LSN / checkpoint 机制），崩溃后无法判断该重放哪些日志，也无法修复部分写脏页。
- **常见坑**：在两阶段提交中，很多人误以为“崩溃在时刻 3（binlog 已完整落盘，redo 处于 prepare）会回滚”——错！因为 binlog 已经持久化且可能已被从库拉走，此时必须**提交**才能保证主从一致。

## 10. SQL 优化

SQL 优化的标准排查路径是：**抓慢 SQL → 看执行计划 → 改索引或重写 SQL → 再次验证执行计划**。

### 10.1 定位慢查询

```sql
SHOW VARIABLES LIKE 'slow_query_log';
SET GLOBAL slow_query_log = ON;
SET GLOBAL long_query_time = 1; -- 超过 1 秒记入慢查询日志（默认 10 秒，仅对新连接生效）
```

**工程注意**：只盯着 `long_query_time = 1s` 会漏掉另一类杀手——**单次耗时 80 ms 但每秒执行 500 次的高频次慢查询**。线上排查应结合 `performance_schema.events_statements_summary_by_digest` 按**总累计耗时**排序，把“单次慢”和“高频累计慢”一起抓出来。

<!--lab:my-slow-->

### 10.2 读懂 EXPLAIN 与 EXPLAIN ANALYZE

```sql
EXPLAIN SELECT o.id, s.title, o.qty
FROM orders o JOIN stock s ON s.sku = o.sku
WHERE o.user_id = 7 AND o.status = 'NEW';
```

核心关注 5 列：

| 列名 | 含义 | 判读标准 |
|---|---|---|
| `type` | 访问类型 | 从好到坏：`system` > `const` > `eq_ref` > `ref` > `range` > `index` > `ALL`。大表出现 **`ALL`（全表扫描）** 或 `index`（全索引扫描）通常需要优化 |
| `key` / `possible_keys` | 实际使用的索引 / 候选索引 | `key` 为 `NULL` 说明没走索引 |
| `key_len` | 实际用到索引的字节数 | 用于判断联合索引到底命中了前几列（受字段类型、字符集、是否可空及变长字节影响） |
| `rows` | 优化器估算的扫描行数 | 越小越好；JOIN 时要注意**外层行数 × 内层每次扫描行数**的乘积放大 |
| `Extra` | 额外执行信息 | `Using index`（覆盖索引，极好）；`Using index condition`（ICP，好）；**`Using filesort`**（无法用索引有序性，需额外排序）和 **`Using temporary`**（建临时表）是重点警惕信号 |

- **`type` 速记**：`const`（主键/唯一键等值）、`eq_ref`（JOIN 时被驱动表按主键/唯一键每次至多匹配 1 行）、`ref`（非唯一索引等值）、`range`（范围扫描）、`ALL`（全表）；
- **`EXPLAIN ANALYZE`（MySQL 8.0.18+）**：会真正执行语句并输出每个算子的**实际耗时、实际输出行数和 `loops`（循环次数）**。普通 `EXPLAIN` 只是估算值（数据倾斜或统计过期时可能差出几十倍），验证优化效果时优先用 `EXPLAIN ANALYZE`；
- **警惕业务层 N+1 查询**：先查 20 条订单，再在 Java `for` 循环里逐条查商品表，会产生 21 次网络往返；应改用 `JOIN` 或收集去重 `sku` 后一次 `IN (...)` 批量查回。

<!--lab:my-explain-->

### 10.3 深分页优化：延迟关联与游标分页

`LIMIT 100000, 20` 之所以慢，是因为 InnoDB 要先扫描并丢弃前 10 万条记录（如果没覆盖索引，还要把这 10 万条全回表读出来再扔掉），开销随 `offset` 线性增长。

#### 方案一：延迟关联（Deferred Join）

先在窄的覆盖索引里只查出目标页的 20 个主键，再回表关联取宽列，省去前 10 万行的回表开销（适合后台必须支持跳页的场景）：

```sql
SELECT o.id, o.created_at, o.price_cent, o.qty
FROM (
  SELECT id, created_at FROM orders
  WHERE user_id = 7
  ORDER BY created_at DESC, id DESC
  LIMIT 100000, 20
) AS page_ids
JOIN orders o ON o.id = page_ids.id
ORDER BY page_ids.created_at DESC, page_ids.id DESC;
```

<!--lab:my-paging-->

#### 方案二：游标分页（Seek / Keyset Pagination，C 端列表首选）

记录上一页最后一条记录的排序值，下一页直接从索引树定位边界，**无论翻到第几页都是 O(log N)**。

**高频坑**：如果按 `created_at` 排序，同一时刻可能有多张订单（例如实验数据中 104 和 105 时间相同）。只写 `created_at < 上页末时间` 会漏单，写 `<=` 又会重复。必须用**带唯一决胜键的复合游标 `(created_at, id)`**：

```sql
-- 假设上一页最后一条是 (created_at = '2026-05-03 08:00:00', id = 105)
SELECT id, created_at, status FROM orders
WHERE user_id = 7
  AND (created_at < '2026-05-03 08:00:00'
       OR (created_at = '2026-05-03 08:00:00' AND id < 105))
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

如果前端只需要“下一页”按钮而不需要总页数，直接 `LIMIT 21` 取 21 条，有第 21 条就展示按钮但只返回前 20 条，彻底省掉昂贵的 `COUNT(*)`。

<!--lab:my-cursor-->

### 10.4 COUNT 系列与其他高频优化

- **`COUNT(*)` vs `COUNT(1)` vs `COUNT(col)`**：
  - `COUNT(*)` 和 `COUNT(1)` 都统计所有可见行，InnoDB 5.7.18+ 对无条件 `COUNT(*)` 会自动选择**体积最小的二级索引**遍历，性能基本一致（MySQL 官方明确不需为 `COUNT(1)` 替换 `COUNT(*)`）；
  - `COUNT(col)` 需要判断 `col IS NOT NULL`，如果 `col` 不在索引里还要回表，最慢；
  - 性能排序：`COUNT(*) ≈ COUNT(1) > COUNT(主键) > COUNT(普通非索引列)`。
- **其他必做检查清单**：
  1. 避免 `SELECT *`，只取业务需要的列，尽量命中覆盖索引；
  2. 让 `ORDER BY` / `GROUP BY` 顺着联合索引顺序走，消除 `Using filesort`；
  3. 排查第 4.6 节的 6 类索引失效场景；
  4. 大批量删除/更新分批提交（每次 500~1000 行），避免长事务锁表与主从延迟。

### 10.5 面试怎么答与常见坑

- **问：线上突然冒出一条慢 SQL，你按什么步骤排查？**  
  答：① 先看是不是系统级问题（锁等待 `innodb_trx`、CPU/IO 打满、连接池耗尽）；② 用 `EXPLAIN` / `EXPLAIN ANALYZE` 看 `type`、`key`、`rows`、`Extra`，定位是否没走索引、回表过多或 `filesort`；③ 检查是否触发索引失效（函数、隐式转换、最左前缀）或深分页；④ 优化索引/改写 SQL 后再跑 `EXPLAIN ANALYZE` 对比扫描行数和耗时。
- **常见坑**：优化完加了新索引却不验证——有时统计信息过期或数据倾斜会导致优化器依然不选新索引，需用 `ANALYZE TABLE` 刷新统计并复核执行计划。

## 11. 分库分表

分库分表会带来跨片查询、分布式事务、扩容迁移等巨大复杂度，**一定是最后手段**。

### 11.1 什么时候拆：先优化再分片

不要机械套用“2000 万行必须分表”。先算容量和瓶颈：单表千万级若查询都走主键/覆盖索引，单机完全扛得住；反过来哪怕只有 100 行商品，每秒几万请求抢同一把键盘，分表也救不了单行锁竞争（要靠限流/队列/库存分段）。

**演进顺序**：先做 **索引优化 + 缓存 + 读写分离 + 历史冷数据归档**，当单库写入吞吐、连接数、磁盘容量或备份恢复时间仍超出单机极限时，再做拆分。

| 拆分方式 | 做法 | 解决什么问题 |
|---|---|---|
| **垂直分库** | 按业务域拆库（用户库、订单库、库存库） | 缓解单库连接数、CPU 与 IO 瓶颈 |
| **垂直分表** | 把宽表拆成高频核心表 + 低频大字段扩展表 | 减小单行宽度，提高 B+ 树单页容纳行数与 Buffer Pool 命中率 |
| **水平分表/分库** | 同一张表按分片键拆到多张结构相同的表/多个库 | 解决单表数据量过大与单库写入瓶颈 |

**拆分后的边界变化**：订单库和库存库分到两个实例后，原来的本地 InnoDB 事务和外键约束全部失效——订单回滚无法自动撤销库存扣减，需要引入最终一致性方案（本地消息表 / TCC / Saga，详见《分布式基础》）。

### 11.2 分片键选择与路由策略

好的分片键必须同时满足两条：
1. **数据分布均匀**：避免数据倾斜和单片热点；
2. **覆盖核心查询路径**：高频业务查询尽量都带上分片键，否则每次查询都要广播到所有分片（扇出放大）。

以订单表为例：
- **按 `user_id` 哈希分片（最常见）**：同一用户的订单都在同一片，用户查订单列表只查 1 片，且 `(user_id, request_id)` 唯一约束仍在单片本地索引内生效！如果客服只有 `order_id`，可以通过“基因法”（把 `user_id` 后几位嵌进 `order_id`）直接解码出分片，无需额外映射表；
- **按 `order_id` 分片**：按订单号查很快，但查用户订单列表要扫全部分片；
- **按时间分表（如按月）**：归档方便，但当月所有写入全部集中在最新一张表，容易产生写热点。

**常用中间件**：
- **ShardingSphere-JDBC**：客户端直连，嵌入应用进程内改写 SQL 与路由，少一跳网络延迟、无单点故障，Java 生态最常用；
- **ShardingSphere-Proxy / MyCat**：独立代理层，对业务代码透明、支持跨语言，但多一层网络与运维成本。

<!--lab:my-route-->

### 11.3 全局主键生成

水平分片后，各分片独立自增主键会撞号，常见全局 ID 方案对比：

| 方案 | 原理 | 优点 | 缺点与注意事项 |
|---|---|---|---|
| **雪花 ID（Snowflake）** | `1 位符号 + 41 位时间戳 + 10 位机器号 + 12 位序号`（64 位 `BIGINT`） | 本地生成无网络开销、**趋势递增**（对 B+ 树友好）、单机每毫秒 4096 个 | 需处理**时钟回拨**与机器号分配冲突 |
| **号段模式（如美团 Leaf）** | 中心库每次批量分配一段号（如 1000 个）缓存在业务节点内存 | 趋势递增、几乎无数据库压力、无时钟回拨问题 | 节点重启会浪费未用完的号段（产生空洞） |
| **Redis 自增** | `INCR` / `INCRBY` | 实现简单、严格递增 | 依赖 Redis 高可用与持久化，网络开销大 |
| **UUID** | 本地随机生成 | 绝对无中心协调 | 36 字节太长且**完全无序**，导致严重页分裂与索引膨胀，不推荐做聚簇主键 |

<!--lab:my-id-->

### 11.4 跨片查询、归并分页与在线扩容

- **跨片 JOIN**：禁止直接跨库 JOIN，改为应用层分次查询再内存组装，或将小维度表设为广播表、高频冗余字段适度反范式；
- **跨片排序与深分页**：假设 4 个分片按时间倒序取全局前 20 条，需向每片各取前 20 条，再用优先队列做**多路归并**（`S × K`）。如果带大偏移量 `LIMIT 100000, 20`，朴素做法每片都要拉 100020 条再归并，直接打爆内存——生产中应改用**游标分页**（把上一页全局最后一条的 `(created_at, id)` 发给各片，各片只需各取 20 条归并），或同步到 Elasticsearch / 数仓支持后台复杂检索；
- **跨片聚合陷阱**：`AVG` 不能直接对各分片的平均值求平均（各片行数不同），必须各片返回 `SUM` 和 `COUNT`，汇总后再相除；
- **在线扩容（不停机迁移）**：
  - 优先采用 **2 的幂次成倍扩容**（如 4 库 → 8 库），每个旧库只需拆成两个新库，迁移路径清晰；
  - 经典**双写迁移四步法**：① 开启双写（新写同时落旧库和新库，以旧库为准）→ ② 后台迁移历史存量数据（注意不要用旧数据覆盖新写入）→ ③ 离线逐键校验对账，修复差异 → ④ 切读到新库，观察无误后切写并下线旧库。

<!--lab:my-merge-->

### 11.5 面试怎么答与常见坑

- **问：分库分表后，既要按 `user_id` 查，又要按 `order_id` 查，怎么设计？**  
  答：用 `user_id` 做分片键保证用户维度单片查询和幂等唯一键有效；生成 `order_id`（如雪花 ID）时，将 `user_id` 哈希后的低几位作为“路由基因”嵌进 `order_id`，按 `order_id` 查时直接取出基因位就能精准定位分片，无需二次查映射表。
- **常见坑**：忽略全局唯一约束——分片后普通唯一索引只能在单片内生效；像“全站手机号唯一”这类跨分片唯一约束，必须单独建一张按手机号分片的索引映射表，或通过外部唯一服务校验。

## 12. 高频自测题与参考资料

### 12.1 分主题高频自测表

先盖住右侧“一句话要点”口头作答，再对照核查；能顺畅答出八成以上并展开底层机制，即可进入下一门课《Redis》。

| 主题 | 面试高频问题 | 一句话要点 |
|---|---|---|
| 架构 | 一条 SQL 的执行流程 | 连接器 → 分析器 → 优化器 → 执行器 → 存储引擎（8.0 已删查询缓存） |
| 引擎 | InnoDB vs MyISAM | 事务、行锁、外键、崩溃恢复、聚簇索引；生产默认 InnoDB |
| 引擎 | Buffer Pool 如何防全表扫描污染 | LRU 分 young/old 两区，新页先入 old 区且停留超阈值才晋升 |
| 索引 | 为什么用 B+ 树 | 非叶子只存键（扇出大、3~4 层扛上亿行），叶子双向链表支持范围查询 |
| 索引 | 聚簇索引 vs 二级索引 | 叶子存整行数据 vs 叶子存索引列 + 主键 |
| 索引 | 回表与覆盖索引 | 二级索引查主键再回聚簇取行；查询列全在索引里即覆盖索引、免回表 |
| 索引 | 最左前缀原则 | 联合索引从左到右连续匹配，跳过列或遇到范围查询即停 |
| 索引 | ICP 索引下推 | 把后续索引列过滤下推到引擎层，减少无效回表次数 |
| 索引 | 索引失效常见场景 | 索引列套函数/运算、索引列被隐式转换、`%` 前缀、破坏最左前缀、OR 未全索引 |
| 事务 | ACID 分别由什么保证 | undo 原子、redo 持久、锁 + MVCC 隔离、约束 + 前三者 + 应用保一致 |
| 事务 | WAL 是什么 | 先顺序写 redo log 刷盘，数据页异步落盘，兼顾持久性与写入性能 |
| 事务 | 事务内唯一键冲突会回滚整笔事务吗 | 不会，1062 默认只回滚当前语句；应用捕获异常后必须显式回滚整个事务 |
| 隔离 | 脏读 / 不可重复读 / 幻读 | 读到未提交数据 / 同一行前后变了 / 同一范围行数变了 |
| 隔离 | MySQL 默认隔离级别 | REPEATABLE READ（RR）；互联网高并发写常配 RC + row binlog |
| 隔离 | RR 如何防幻读 | 快照读靠复用 ReadView；当前读在索引范围上靠间隙锁/临键锁 |
| 隔离 | 快照读 vs 当前读 | 普通 SELECT 不加锁读快照 vs `FOR UPDATE`/DML 加锁读最新已提交数据 |
| MVCC | 隐藏列有哪些 | `DB_TRX_ID`（事务 ID）、`DB_ROLL_PTR`（回滚指针）、`DB_ROW_ID` |
| MVCC | ReadView 可见性规则 | 自己可见、`< min` 可见、`>= max` 不可见、在 `m_ids` 不可见、否则可见 |
| MVCC | RC vs RR 的 MVCC 区别 | RC 每次 SELECT 重建 ReadView；RR 首次 SELECT 生成后全程复用 |
| 锁 | MDL 元数据锁的线上坑 | 长事务持 MDL 读锁会堵住 DDL 的写锁，进而堵死后面所有新 DML |
| 锁 | 行锁分类 | 记录锁（单行）、间隙锁（开区间防插入）、临键锁（左开右闭，RR 默认） |
| 锁 | 意向锁的作用 | 表级预告行锁意图，让表锁 O(1) 判断冲突，不用逐行扫描 |
| 锁 | 死锁怎么处理与预防 | 自动回滚代价小的事务（报 1213），应用重试；固定加锁顺序、走索引、短事务 |
| 日志 | redo log vs binlog | 引擎层物理循环写（崩溃恢复） vs Server 层逻辑追加写（复制归档） |
| 日志 | undo log 的两大作用 | 事务回滚（原子性） + MVCC 历史版本链 |
| 日志 | 两阶段提交怎么保一致 | `redo prepare(XID) → binlog(XID) → redo commit`，重启按 binlog 完整性裁决 |
| 日志 | 生产“双 1”配置 | `innodb_flush_log_at_trx_commit = 1` 且 `sync_binlog = 1` |
| 日志 | 主从延迟原因与缓解 | 串行重放/大事务/无主键/从库读压；开并行复制、拆大事务、强一致读走主库 |
| 优化 | EXPLAIN 核心看什么 | `type`、`key`、`key_len`、`rows`、`Extra`（警惕 `ALL`/`filesort`/`temporary`） |
| 优化 | 深分页怎么优化 | 延迟关联（减少无效回表）或复合游标分页（直接定位边界） |
| 优化 | `COUNT(*)` 性能排序 | `COUNT(*) ≈ COUNT(1) > COUNT(主键) > COUNT(非索引列)` |
| 分片 | 垂直拆分 vs 水平拆分 | 按业务/字段拆 vs 按数据行拆；先优化归档再拆 |
| 分片 | 分片键要求 | 分布均匀 + 覆盖核心查询路由（常用 `user_id` 哈希 + 基因法 `order_id`） |
| 分片 | 全局主键怎么选 | 雪花 ID 或号段模式（趋势递增）；少用无序 UUID |
| 分片 | 跨片分页与扩容 | 多路归并（优先游标分页）+ 成倍双写迁移四步法 |

### 12.2 追问型自测（只给提示不给答案）

下面 5 题是“答对一句话后常被继续追问”的深水题，先按提示口头推导，再回对应章节核对：

1. 同样是类型不匹配，为什么 `WHERE phone = 13800138000` 失效，而 `WHERE id = '101'` 不失效？（提示：看隐式 `CAST` 作用在索引列还是常量上）
2. 覆盖索引没有 `DB_TRX_ID` 隐藏列，它是怎么在 MVCC 下判断可见性的？（提示：二级索引页头的 `PAGE_MAX_TRX_ID`）
3. RR 级别下，什么时候仍会出现“多出一行”的幻读现象？（提示：同一事务内先快照读，再对新提交行执行当前读更新）
4. 两阶段提交如果在“binlog 写完刷盘、redo commit 之前”崩溃，重启后是提交还是回滚？为什么？（提示：binlog 可能已被从库同步，按 XID 完整性裁决）
5. 同一秒内有两张订单，为什么只用 `created_at < 上页末时间` 做游标分页会漏单？（提示：复合游标 `(created_at, id)`）

### 12.3 考前 30 分钟速记

> 速记只是开场骨架，面试时每个点都要能展开三层：**机制怎么实现 → 为什么这样设计 → 边界与代价是什么**。

- **B+ 树**：非叶子只存键（扇出大、3~4 层扛上亿行），叶子双向链表支持范围；聚簇叶子存整行，二级叶子存主键，查全在索引内就是覆盖索引免回表；
- **ACID**：undo 保原子、redo（WAL）保持久、锁 + MVCC 保隔离、约束与应用共同保一致；
- **MVCC**：隐藏列 `trx_id` + `roll_ptr` 串起 undo 版本链，ReadView 按高低水位和活跃集合判可见；RC 每次生成，RR 首次生成后复用；
- **隔离与锁**：InnoDB 默认 RR，快照读靠 MVCC，当前读靠临键锁/间隙锁防幻读；死锁自动回滚代价小的一方，靠固定加锁顺序和短事务预防；
- **三大日志**：redo 引擎层物理循环写做崩溃恢复，undo 引擎层逻辑写做回滚和 MVCC，binlog Server 层逻辑追加写做复制归档；两阶段提交用 XID 对齐 redo 与 binlog；
- **SQL 优化**：慢日志 + `EXPLAIN ANALYZE` 定位，消灭 `ALL` / `filesort` / 索引失效，深分页用延迟关联或复合游标；
- **分库分表**：先优化再拆，垂直拆业务/宽列、水平拆数据行；分片键要均匀可路由，雪花 ID / 号段做全局主键，双写四步平滑扩容。

### 工单 417 · 没有收到提交回执，如何找回那笔订单 {#case-417}

工单 417 里，用户 417 购买 1 把键盘，请求号是 `R417`。网关 100 ms 超时，工作线程在第 104 ms 才发出更新。客服查询订单列表时没有找到这一单，仓库也还没收到通知。现在客户端拿原请求号再提交一次，会不会扣掉两把键盘？

我们在 `forge_shop` 实验库（MySQL 8.0 + InnoDB，两个独立连接指向同一主库，沿用 `orders` 上的 `UNIQUE KEY uq_request (user_id, request_id)`）分三幕重放这次事故。先确认基线：`sku = 10` 可售数为 2，订单 941701/941702 与 `(417, 'R417')` 均不存在：

```sql
USE forge_shop;
SELECT @@server_uuid, CONNECTION_ID(), @@session.transaction_isolation;
SELECT available FROM stock WHERE sku = 10;
SELECT id, user_id, request_id, status FROM orders
WHERE id IN (941701, 941702) OR (user_id = 417 AND request_id = 'R417');
```

#### 第一幕：为什么“主库已提交”和“客服查不到”同时为真

连接 B 模拟客服的长只读事务，先开启 RR 事务做一次快照读：

```sql
-- 连接 B（客服）
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT id FROM orders WHERE user_id = 417 AND request_id = 'R417';
-- 结果为空，但 B 已在此刻固定了 ReadView
```

连接 A 模拟已超过网关截止时间但仍在执行的工作线程，完成扣库存并插单提交（假设提交回执在网络返回途中丢失，客户端只看到超时）：

```sql
-- 连接 A（下单工作线程）
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND available >= 1;
SELECT ROW_COUNT() AS changed; -- 应为 1
INSERT INTO orders
  (id, user_id, request_id, sku, qty, price_cent, status, created_at)
VALUES
  (941701, 417, 'R417', 10, 1, 12900, 'NEW', UTC_TIMESTAMP(6));
COMMIT;
```

回到连接 B，在同一个事务里先后执行普通查询和加锁读：

```sql
-- 连接 B（客服）
SELECT id, status FROM orders WHERE user_id = 417 AND request_id = 'R417';          -- 仍为空（沿用旧 ReadView）
SELECT id, status FROM orders WHERE user_id = 417 AND request_id = 'R417' FOR SHARE; -- 读到 941701, NEW（当前读）
ROLLBACK;
```

**结论**：同一主库、同一条件，普通读沿用旧快照看不到新提交行，而 `FOR SHARE` 当前读（或结束旧事务后新开短查询）立即能看到 `941701`。如果是读写分离架构，从库复制延迟同样会让客服一时查不到主库已提交的订单。

#### 第二幕：唯一键拦住了重复订单，能自动拦住第二次扣库存吗

连接 B 模拟**错误实现的重试线程**：先扣库存，再插入新订单 941702（复用同一请求号 `R417`）：

```sql
-- 连接 B（重试线程）
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND available >= 1;
SELECT ROW_COUNT() AS changed; -- 命中 1 行，此时事务内库存已减到 0
INSERT INTO orders
  (id, user_id, request_id, sku, qty, price_cent, status, created_at)
VALUES
  (941702, 417, 'R417', 10, 1, 12900, 'NEW', UTC_TIMESTAMP(6));
-- 触发 1062 Duplicate entry for key 'orders.uq_request'
```

此时**绝不能**捕获 1062 异常后直接返回成功或继续 `COMMIT`！因为 1062 只回滚失败的 `INSERT`，前面成功的 `UPDATE stock` 仍在事务里。检查未提交值后必须显式回滚整个事务，再用总量守恒对账：

```sql
SELECT available AS own_uncommitted FROM stock WHERE sku = 10; -- 回滚前看到 0
ROLLBACK;
SELECT available AS confirmed FROM stock WHERE sku = 10;       -- 回滚后恢复为 1

-- 总量守恒对账：初始 6 - 可售 1 - 未取消占用 5 = 缺口 0
SELECT s.sku, s.initial_qty, s.available,
       COALESCE(SUM(CASE WHEN o.status IN ('NEW', 'PAID') THEN o.qty ELSE 0 END), 0) AS reserved,
       s.initial_qty - s.available -
       COALESCE(SUM(CASE WHEN o.status IN ('NEW', 'PAID') THEN o.qty ELSE 0 END), 0) AS gap
FROM stock AS s LEFT JOIN orders AS o ON o.sku = s.sku
WHERE s.sku = 10
GROUP BY s.sku, s.initial_qty, s.available;
```

如果错误分支误走 `COMMIT`，表里虽然查不出重复订单，但对账缺口 `gap` 会变成 1——库存凭空少了一件。

<!--lab:my-case-->

#### 第三幕：新事务也查不到时，如何安全重试

如果连接 A 的事务尚未提交（卡在提交前），连接 B 即便在主库开启全新一致性读，看到的依然是空集，此时仍不能断言“上一次失败”。安全的重试闭环必须沿用原请求号，让两次尝试在唯一约束上竞争，且任何冲突都先完整回滚再查赢家结果：

```mermaid
flowchart TD
    U[提交结果未知] --> Q[主库新事务查请求号]
    Q -->|已存在| C{原始参数相同吗}
    Q -->|暂时查不到| R[用原请求号走受保护的下单流程]
    R -->|成功| O[返回订单]
    R -->|请求号冲突| B[回滚本次完整事务]
    B --> Q
    R -->|再次超时| W[保留待确认状态]
    C -->|是| O
    C -->|否| X[报告请求号冲突]
```

**给客服的准确答复**：原请求已生成订单 `941701`（状态 `NEW`，键盘可售剩余 1 件）；不能据此答复“已付款”或“仓库已发货”，这两项需分别查支付流水和出库事实。若重试携带了新报价，则进入跨服务幂等判定问题。

> **跨书实训 4 / 8**　[上一篇 · 一张延迟曲线能给垃圾回收定责吗](03-JVM.md#case-417)　·　[下一篇 · 重试遇到新价格，还算同一个请求吗](12-分布式基础.md#case-417)

### 12.4 参考资料

- [MySQL 8.0 官方文档：InnoDB 索引与聚簇存储](https://dev.mysql.com/doc/refman/8.0/en/innodb-index-types.html)
- [MySQL 8.0 官方文档：InnoDB 事务、一致性读与锁](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-transaction-model.html)
- [MySQL 8.0 官方文档：EXPLAIN 与执行计划输出](https://dev.mysql.com/doc/refman/8.0/en/explain-output.html)
- [JavaGuide：MySQL 索引详解](https://javaguide.cn/database/mysql/mysql-index.html)
- [JavaGuide：MySQL 事务隔离级别与 MVCC](https://javaguide.cn/database/mysql/transaction-isolation-level.html)
- [JavaGuide：MySQL 三大日志](https://javaguide.cn/database/mysql/mysql-logs.html)
- 《高性能 MySQL（第 4 版）》 / 《MySQL 技术内幕：InnoDB 存储引擎》
