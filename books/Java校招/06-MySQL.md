# MySQL：索引、事务、MVCC 与优化

周五晚上，一款机械键盘只剩最后两把。顾客连点了两次“购买”，页面先是请求超时，刷新后订单列表里什么也没看到；可仓库那边却已经打出来一张发货单。如果现在让你接手这个 Java 下单接口，你敢不敢再扣一次库存？

这本笔记就从这次线上超时事故讲起。MySQL 面试和工程排查的核心，从来不是背几条八股结论，而是搞清楚：**一条 SQL 在引擎里怎么跑、并发时谁能看见谁的修改、机器断电后哪笔账算数**。学完这 12 章，你要能拿数据库里的真实证据，把“为什么超时、为什么查不到、为什么不会多卖一把键盘”讲得清清楚楚。

## 1. 怎么用这份笔记

全书围绕同一套极简电商模型（`forge_shop` 库里的 `stock` 库存表和 `orders` 订单表）展开。从最基础的建表、对账 SQL，一路推演到 B+ 树、事务隔离、MVCC、锁、三大日志、执行计划优化与分库分表。这样前面写过的表结构和数据，后面每一章都能直接拿来复现并发问题，不用每次重新理解业务背景。

### 实验环境准备

建议准备一个可以随时重置的本地 **MySQL 8.0（推荐 8.0.22 及以上）** 实验实例，表引擎统一用 InnoDB，这样可以完整跑通生效的 [CHECK 约束](https://dev.mysql.com/doc/refman/8.0/en/create-table-check-constraints.html)、8.0.18 引入的 [EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.0/en/explain.html) 以及较新的复制状态命令。千万不要把实验连到生产或测试业务库。

打开**两个独立的 SQL 客户端窗口**（记作会话 A 和会话 B），先执行下面这条查询确认环境：

```sql
SELECT VERSION(), CONNECTION_ID(), DATABASE(),
       @@session.autocommit, @@session.transaction_isolation,
       @@session.sql_mode, @@innodb_page_size;
```

确认两件事：
1. A 和 B 返回的 `CONNECTION_ID()` **必须不同**——如果两个窗口共用一个物理连接，B 会直接读到 A 未提交的修改，并发实验就会失真。
2. 客户端不能“每执行一句就自动重连”，否则事务、临时表和行锁都会在下一句之前消失。

默认情况下，后续实验均假设 `autocommit = 1`、严格模式开启；每轮并发实验都会显式声明隔离级别。

### 实验阅读约定

- 第 2 章的建库与初始化脚本在空库里跑一次即可，之后每个新连接先执行 `USE forge_shop;`。除明确标出“提交与清理”的实验外，练习写入默认用 `ROLLBACK;` 收尾，保持样本干净。建表、加索引等 DDL 会触发[隐式提交](https://dev.mysql.com/doc/refman/8.0/en/implicit-commit.html)，务必单独执行。
- 看到 `A1 → B1 → A2` 这样的双会话步骤时，按顺序切换窗口逐句执行。遇到阻塞等待，让那个窗口停着，切回持锁窗口继续操作，不要整段全选直接跑。
- 文中写“应返回 2 行”的结果都可以按样本逐行手算验算；写“优化器可能选择某索引”的地方，请以自己实例的 `EXPLAIN` 实际输出为准——统计信息、缓存冷热和数据分布都会影响代价估算。
- 查看 `performance_schema` 锁表或主从复制状态需要相应权限；普通练习账号也可以先通过阻塞现象、影响行数和返回值验证核心推论。

## 目录

| 章节 | 学完本章你能搞定什么 |
|---|---|
| [2. 学习地图：MySQL 考什么](#2-学习地图mysql-考什么) | 建好可手算的订单与库存样本，避开 NULL、JOIN 与窗口函数陷阱 |
| [3. 架构与存储引擎](#3-架构与存储引擎) | 讲清一条 SQL 从连接到数据页的全链路，读懂 Buffer Pool 与存储引擎取舍 |
| [4. 索引与 B+ 树](#4-索引与-b-树) | 手算 B+ 树高度，独立设计联合索引、覆盖索引与 ICP 优化方案 |
| [5. 事务与 ACID](#5-事务与-acid) | 写出防超卖、可幂等重试的下单事务，避开 JDBC 与 Spring 事务坑 |
| [6. 并发问题与隔离级别](#6-并发问题与隔离级别) | 用双会话复现脏读、不可重复读、幻读与写偏差，分清快照读和当前读 |
| [7. MVCC 原理](#7-mvcc-原理) | 手推 ReadView 四要素与版本链可见性，排查长事务导致的 Purge 积压 |
| [8. 锁机制](#8-锁机制) | 画出 Record/Gap/Next-Key 锁区间，分析死锁等待图并落地防死锁重试 |
| [9. 日志体系：binlog、redo log、undo log](#9-日志体系binlogredo-logundo-log) | 讲透 WAL、2PC 崩溃恢复、PITR 回放、组提交与并行复制延迟排查 |
| [10. SQL 优化](#10-sql-优化) | 看懂 EXPLAIN 与 EXPLAIN ANALYZE，算准 key_len，解决深分页与排序瓶颈 |
| [11. 分库分表](#11-分库分表) | 设计分片路由（基因法）、Snowflake 发号、跨片归并、平滑迁移与对账 |
| [12. 高频自测题与参考资料](#12-高频自测题与参考资料) | 独立完成高频面试追问与工单 417 全链路事故复盘 |

---

## 2. 学习地图：MySQL 考什么

### 2.1 先把模糊需求写成可检查的数学不变式

“用户可以买键盘”这句话太模糊，没法直接写进数据库约束。我们先给业务立几条清晰、可验证的规矩：

1. 一张订单只买一种 SKU（一个具体规格的商品）。
2. 下单即占库存，支付时不再扣库存，取消订单时只释放一次库存。
3. 订单状态只有 `NEW`（待支付）、`PAID`（已支付）、`CANCELLED`（已取消）三种，且只允许 `NEW -> PAID` 或 `NEW -> CANCELLED`。
4. 在没有补货和退货的前提下，对每一种 SKU，任何合法提交之后都必须满足守恒式：
   $$\text{initial\_qty} = \text{available} + \sum_{\text{status} \neq \text{'CANCELLED'}} \text{qty}$$
5. **幂等性要求**：同一个用户用同一个请求号 `request_id` 重试，最多只能生成一张订单；即便原订单已经取消，重放旧请求号也不能再买一张新的（想重买就换新请求号）。

把需求拆到这里，职责就清楚了：跨表库存守恒靠事务协议和定期对账保证，同用户防重下单可以直接交给数据库唯一索引 `UNIQUE(user_id, request_id)` 兜底。

### 2.2 建库、建表与可手算的初始样本

建表时把能交给数据库守门的原则直接写进表定义：金额用整数“分”记录成交单价（避免浮点误差，也不受后续商品调价影响）；时间统一存 UTC 的 `DATETIME(6)`（精确到微秒）；请求号和状态用 `ascii_bin`，明确大小写敏感且不混入多字节字符。

```sql
CREATE DATABASE forge_shop CHARACTER SET utf8mb4;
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
  CHECK (status IN ('NEW','PAID','CANCELLED')),
  CHECK ((status='PAID' AND paid_at IS NOT NULL)
      OR (status<>'PAID' AND paid_at IS NULL))
) ENGINE=InnoDB;
```

注意一个常见细节：`CHECK (qty > 0)` 本身拦不住 `NULL`，因为在 SQL 里 `NULL > 0` 得到的是 `UNKNOWN`，而 `CHECK` 只有在表达式明确为 `FALSE` 时才拒绝写入。因此关键列必须同时声明 `NOT NULL`。

接下来写入 3 种商品和 5 张初始订单：

```sql
INSERT INTO stock(sku,title,initial_qty,available) VALUES
 (10,'键盘',6,2),(20,'鼠标',5,3),(30,'支架',4,4);

INSERT INTO orders
 (id,user_id,request_id,sku,qty,price_cent,status,created_at,paid_at)
VALUES
 (101,7,'a',10,1,19900,'PAID','2026-05-01 09:00','2026-05-01 09:05'),
 (102,7,'b',20,2,4900,'NEW','2026-05-02 10:00',NULL),
 (103,8,'a',10,2,18900,'PAID','2026-05-02 11:00','2026-05-02 11:02'),
 (104,7,'c',10,1,19900,'CANCELLED','2026-05-03 08:00',NULL),
 (105,7,'d',10,1,19900,'NEW','2026-05-03 08:00',NULL);

SHOW CREATE TABLE orders;
SELECT * FROM stock ORDER BY sku;
```

手动核对一下初始账目：
- **键盘（sku=10）**：初始 6 把，订单 101（1 把）、103（2 把）、105（1 把）有效占用共 4 把，104 已取消退回库存，所以 `available = 2`。
- **鼠标（sku=20）**：初始 5 只，102 占用 2 只，剩 3 只。
- **支架（sku=30）**：初始 4 个，还没有任何订单，剩 4 个。
- 刻意设计的两个边界点：101 和 103 的 `request_id` 都是 `'a'`，但属于不同用户（7 和 8），所以唯一键 `(user_id, request_id)` 允许共存；104 和 105 的 `created_at` 完全相同，后面讲分页时你会看到，只按时间翻页会在这里丢单。

### 2.3 SQL 的逻辑执行顺序与 NULL 三值逻辑

先看一条最常见的订单列表查询：

```sql
SELECT id, created_at, qty * price_cent AS amount_cent
FROM orders
WHERE user_id = 7 AND status <> 'CANCELLED'
ORDER BY created_at DESC, id DESC
LIMIT 2;
```

这条 SQL 筛选出用户 7 的未取消订单（101、102、105），按时间倒序、同时间按编号倒序排好，取前两条，返回 105（19900 分）和 102（9800 分）。

新手常踩的一个坑是直接在 `WHERE` 里写 `WHERE amount_cent > 10000`，结果报 `Unknown column 'amount_cent' in 'where clause'`。原因在于 **SQL 的逻辑执行顺序和书写顺序并不一致**：

```text
1. FROM / JOIN    确定输入表并做连接，生成虚拟表
2. WHERE          按行过滤（此时 SELECT 里的列别名还没生成！）
3. GROUP BY       按分组键折叠行
4. HAVING         对分组聚合后的结果再过滤
5. SELECT         计算投影表达式并赋予列别名（如 AS amount_cent）
6. DISTINCT       去重
7. ORDER BY       排序（此时可以使用 SELECT 的别名）
8. LIMIT          截断输出行数
```

因为 `WHERE` 跑在 `SELECT` 之前，过滤时 `amount_cent` 这个别名根本还不存在。顺便一提，这里说的是**逻辑求值顺序**；物理执行时，如果索引本身已经按 `(user_id, created_at, id)` 排好序，优化器完全可以直接反向读两条就停，不必真的把全表先排完再截断。

#### NULL 的三值逻辑：为什么 `NOT IN (..., NULL)` 一行都查不到

SQL 的布尔逻辑不是“真/假”二值，而是 **TRUE / FALSE / UNKNOWN** 三值。`WHERE` 子句**只保留结果为 TRUE 的行**，FALSE 和 UNKNOWN 都会被过滤掉。所以判断空值必须写 `paid_at IS NULL`，写成 `paid_at = NULL` 永远得到 UNKNOWN，一行也选不出来。

更隐蔽的坑藏在 `NOT IN` 里。假设对账文件导进来三个订单号：`101`、`103`，以及一条解析失败变成 `NULL` 的脏数据。你想查“不在对账文件里的订单”，直观写了 `WHERE id NOT IN (101, 103, NULL)`，结果竟然返回空集！把它放到 `SELECT` 里一眼就能看穿：

```sql
SELECT id,
       id = 101 AS match_101,
       id = 103 AS match_103,
       id IN (101, 103, NULL) AS in_bill,
       id NOT IN (101, 103, NULL) AS not_in_bill
FROM orders ORDER BY id;
```

| id | match_101 | match_103 | in_bill | not_in_bill |
|---:|---:|---:|---:|---:|
| 101 | 1 | 0 | 1 | 0 |
| 102 | 0 | 0 | NULL | NULL |
| 103 | 0 | 1 | 1 | 0 |
| 104 | 0 | 0 | NULL | NULL |
| 105 | 0 | 0 | NULL | NULL |

为什么 102 的 `not_in_bill` 是 `NULL`？把 `id NOT IN (101, 103, NULL)` 展开，它等价于：
`id <> 101 AND id <> 103 AND id <> NULL`
对 102 来说，前两项都是 TRUE，第三项 `102 <> NULL` 是 UNKNOWN，`TRUE AND TRUE AND UNKNOWN` 的结果还是 UNKNOWN，于是 102、104、105 全被 `WHERE` 扔掉了！

工程里排查“不在某集合中”的记录，推荐用 `NOT EXISTS`（只关心是否存在明确匹配的行，不受 `NULL` 污染），同时单独统计脏数据条数，参阅 [NULL 的行为](https://dev.mysql.com/doc/refman/8.0/en/working-with-null.html) 与 [EXISTS 语义](https://dev.mysql.com/doc/refman/8.0/en/exists-and-not-exists-subqueries.html)：

```sql
WITH bill AS (
  SELECT 101 AS oid UNION ALL SELECT 103 UNION ALL SELECT NULL
)
SELECT o.id,
       (SELECT COUNT(*) FROM bill WHERE oid IS NULL) AS invalid_bill_rows
FROM orders AS o
WHERE NOT EXISTS (SELECT 1 FROM bill AS b WHERE b.oid = o.id)
ORDER BY o.id;
```

对 102 而言，内层逐行比对没有一行返回 TRUE，所以内层为空，`NOT EXISTS` 为 TRUE，102、104、105 正确保留，同时 `invalid_bill_rows = 1` 提醒你文件里有一条待修的脏数据。

#### 聚合函数遇到 NULL：同一列金额怎么算出三种均值

```sql
SELECT COUNT(*) AS total_orders,
       COUNT(status = 'PAID') AS wrong_paid_cnt,
       COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_cnt,
       AVG(CASE WHEN status = 'PAID' THEN qty * price_cent END) AS avg_per_paid,
       AVG(CASE WHEN status = 'PAID' THEN qty * price_cent ELSE 0 END) AS avg_per_all,
       SUM(CASE WHEN status = 'PAID' THEN qty * price_cent END)
       / NULLIF(SUM(CASE WHEN status = 'PAID' THEN qty END), 0) AS avg_per_piece
FROM orders;
```

这 6 列结果依次是：`5`、`5`、`2`、`28850`、`11540`、`19233.33`。看清楚三个坑：
1. **`COUNT(status = 'PAID')` 为什么是 5 而不是 2？** 因为 `status = 'PAID'` 在 MySQL 里返回 `1` 或 `0`，而 `0` 不是 `NULL`，`COUNT(expr)` 会把 `0` 也数进去！不写 `ELSE` 的 `CASE WHEN` 对未命中行返回 `NULL`，才会被 `COUNT` 正确跳过。
2. **`AVG` 会自动忽略 `NULL`**：不写 `ELSE 0` 时，分母是 2 笔已支付订单（`57700 / 2 = 28850`）；补上 `ELSE 0` 后，分母变成全部 5 张订单（`57700 / 5 = 11540`）。
3. **按件均价不能直接 `AVG(price_cent)`**：那样买 1 件和买 2 件权重一样，正确做法是“总成交额 / 总成交件数”，并用 `NULLIF(..., 0)` 防止除零。

如果给整句加上 `WHERE sku = 30`（没有任何订单的支架），前三列为 0，后三列为 `NULL`；如果再加 `GROUP BY sku`，结果集连一行都不会返回。Java 侧取值时要区分“有一行但值为 NULL”和“空结果集”。

### 2.4 `LEFT JOIN` 对账：`ON` vs `WHERE` 与一对多乘法膨胀

现在把 2.1 节的库存守恒式翻译成一条真正能跑的对账 SQL：

```sql
SELECT s.sku, s.initial_qty, s.available,
       COUNT(o.id) AS active_orders,
       COALESCE(SUM(o.qty), 0) AS held,
       s.initial_qty - s.available - COALESCE(SUM(o.qty), 0) AS diff
FROM stock AS s
LEFT JOIN orders AS o
  ON o.sku = s.sku AND o.status <> 'CANCELLED'
GROUP BY s.sku, s.initial_qty, s.available
ORDER BY s.sku;
```

| sku | initial_qty | available | active_orders | held | diff |
|---|---:|---:|---:|---:|---:|
| 10 | 6 | 2 | 3 | 4 | 0 |
| 20 | 5 | 3 | 1 | 2 | 0 |
| 30 | 4 | 4 | 0 | 0 | 0 |

这里藏着面试和线上最常写错的一条规则：**`LEFT JOIN` 中右表的过滤条件，写在 `ON` 和写在 `WHERE` 里结果完全不同**。
- 写在 `ON` 里（`ON o.sku = s.sku AND o.status <> 'CANCELLED'`）：先按条件去匹配右表，匹配不到（比如支架 30 没订单，或者某商品只有取消单）时，左表行依然保留，右表列补 `NULL`。接着 `COUNT(o.id)` 得到 0，`COALESCE(SUM(o.qty), 0)` 把 `NULL` 转成 0，支架稳稳地留在报表里。
- 如果误把 `o.status <> 'CANCELLED'` 移到 `WHERE` 里：连接完成后，支架那一行的 `o.status` 是 `NULL`，`NULL <> 'CANCELLED'` 为 UNKNOWN，直接被 `WHERE` 整行滤掉！哪怕你补一个 `OR o.id IS NULL`，如果某商品恰好只有一张 `CANCELLED` 订单，它匹配上了真实行（`o.id IS NOT NULL`），却又过不了 `status <> 'CANCELLED'`，照样会凭空消失。

另外注意：连接后键盘的 `stock` 行被复制了 3 份，千万不要对左表字段写 `SUM(s.available)`，否则会把 2 加三遍。线上只想告警不平的账，在 `GROUP BY` 后面加 `HAVING diff <> 0` 即可。

#### 一对多再接一对多：为什么订单金额凭空翻了 6 倍

假设已支付订单关联了两张独立的明细表：仓库拆包表 `parcel_lab`（101 有 1 个包裹，103 有 2 个包裹）和客服标签表 `tag_lab`（103 有 3 个标签）。如果你图省事，一口气连续 `LEFT JOIN` 两张表再 `SUM`：

```sql
CREATE TEMPORARY TABLE parcel_lab (
  oid BIGINT, parcel_no INT, PRIMARY KEY(oid, parcel_no)
) ENGINE=InnoDB;
CREATE TEMPORARY TABLE tag_lab (
  oid BIGINT, tag_no INT, PRIMARY KEY(oid, tag_no)
) ENGINE=InnoDB;
INSERT INTO parcel_lab VALUES (101,1),(103,1),(103,2);
INSERT INTO tag_lab VALUES (103,7),(103,8),(103,9);

SELECT o.id, p.parcel_no, t.tag_no, o.qty * o.price_cent AS cents
FROM orders o
LEFT JOIN parcel_lab p ON p.oid = o.id
LEFT JOIN tag_lab t ON t.oid = o.id
WHERE o.status = 'PAID'
ORDER BY o.id, p.parcel_no, t.tag_no;
```

把展开后的行打出来就明白了：103 的 2 个包裹和 3 个标签做了笛卡尔积，变成了 `2 × 3 = 6` 行！此时直接 `SUM(o.qty * o.price_cent)`，103 的 37800 分会被加 6 遍，总成交额暴涨成 246700 分，包裹数和标签数也被重复计数。

有人会想到用 `SUM(DISTINCT qty * price_cent)` 凑合，这绝对不行——只要两张不同订单刚好金额相同（比如 101 和 105 都是 19900 分），`DISTINCT` 就会把两笔真实交易合并成一笔！正确做法是**先按各自的一对多维度分别聚合到“每单一行”，再与主表连接**：

```sql
WITH packages AS (
  SELECT oid, COUNT(*) AS n FROM parcel_lab GROUP BY oid
), labels AS (
  SELECT oid, COUNT(*) AS n FROM tag_lab GROUP BY oid
)
SELECT COUNT(*) AS orders_cnt,
       SUM(o.qty * o.price_cent) AS total_cents,
       SUM(COALESCE(p.n, 0)) AS total_parcels,
       SUM(COALESCE(t.n, 0)) AS total_tags
FROM orders o
LEFT JOIN packages p ON p.oid = o.id
LEFT JOIN labels t ON t.oid = o.id
WHERE o.status = 'PAID';

DROP TEMPORARY TABLE parcel_lab, tag_lab;
```

结果干净准确：2 笔订单、57700 分、3 个包裹、3 个标签。如果需求只是“至少有一个包裹的订单金额”，直接用 `EXISTS` 过滤主表即可，连聚合都省了。

### 2.5 窗口函数：取每人最新一单与累计金额

取“每个用户的最新一张订单”，不能简单写 `GROUP BY user_id` 配 `MAX(id)` 和 `MAX(created_at)`——老数据导入时大编号完全可能对应更早时间，分别取最大值甚至会拼出一张不存在的订单。用 MySQL 8.0 的窗口函数一步到位：

```sql
WITH ranked AS (
  SELECT user_id, id, created_at, status,
         ROW_NUMBER() OVER (
           PARTITION BY user_id ORDER BY created_at DESC, id DESC
         ) AS rn
  FROM orders
)
SELECT user_id, id, status FROM ranked WHERE rn = 1 ORDER BY user_id;
```

窗口函数不会把明细折叠成一行，而是在每个 `user_id` 分区内按时间、编号倒序打上 1、2、3 序号，外层直接取 `rn = 1` 得到 `(7, 105)` 和 `(8, 103)`。

注意两个高频易错点：
1. **先过滤再编号 vs 先编号再过滤**：“每人最近一笔已支付订单”要把 `WHERE status = 'PAID'` 写在 CTE 内层（用户 7 返回 101）；“最近一笔恰好已支付的用户”要把条件写在外层 `WHERE rn = 1 AND status = 'PAID'`（用户 7 最新单 105 是 NEW，被淘汰，只剩用户 8）。
2. **`RANGE` 默认边框 vs `ROWS` 物理行边框**：计算用户 7 按时间累加的下单金额时，104 和 105 的 `created_at` 相同。只写 `SUM(qty*price_cent) OVER (ORDER BY created_at)` 时，默认边框是 `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`，会把所有与当前行排序值相同的“同伴”一起算进去，所以 104 和 105 都会显示 69500；加上唯一决胜键 `id` 并显式声明 `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`，才会严格逐行累加（104 显示 49600，105 显示 69500）。详见[窗口边框定义](https://dev.mysql.com/doc/refman/8.0/en/window-functions-frames.html)。

```sql
SELECT id, created_at, qty * price_cent AS cents,
       SUM(qty * price_cent) OVER (ORDER BY created_at) AS by_range,
       SUM(qty * price_cent) OVER (
         ORDER BY created_at, id
         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS by_rows,
       LAG(id) OVER (ORDER BY created_at, id) AS prev_id
FROM orders WHERE user_id = 7
ORDER BY created_at, id;
```

---

## 3. 架构与存储引擎

### 3.1 一条 SQL 在 MySQL 里经历了什么

先理清一条最容易混淆的边界：**一次 HTTP 请求、一个 Java 线程、一条 MySQL 会话（Connection）、一个数据库事务，四者的生命周期各不相同**。连接池复用物理连接，而事务严格绑定在单个连接上。如果你的下单代码里，扣库存从连接 A 执行、写订单从连接 B 执行，A 回滚时根本撤不掉 B 已经提交的订单。

下面用服务端预处理语句（`PREPARE`）走一遍按请求号查订单的流程：

```sql
PREPARE lookup_order FROM
  'SELECT id, status FROM orders WHERE user_id = ? AND request_id = ?';
SET @u = 7, @r = 'a';
EXECUTE lookup_order USING @u, @r;
SET @u = 8;
EXECUTE lookup_order USING @u, @r;
DEALLOCATE PREPARE lookup_order;
```

依次返回 `(101, PAID)` 和 `(103, PAID)`。占位符 `?` 只能绑定数据值，不能绑定表名、列名或排序方向（动态排序必须在 Java 层做白名单校验）。特别注意：**服务端 `PREPARE` 的名字属于当前会话作用域**。如果你在会话 A 定义了 `lookup_order`，切到会话 B 直接 `EXECUTE lookup_order`，即使库名和账号完全一样，也会立刻报 `Unknown prepared statement handler`。另外，JDBC 的 `PreparedStatement` 是否走服务端预处理还取决于驱动参数（如 `useServerPrepStmts`），不能只看 Java 类名就断定省了一次网络往返。

一条查询进入 MySQL 后，依次经过连接层、Server 层和存储引擎层：

```mermaid
sequenceDiagram
    participant J as Java 应用
    participant S as Server 层
    participant I as InnoDB 引擎
    participant P as Buffer Pool
    J->>S: 发送绑定参数与 SQL
    S->>S: 词法/语法分析、语义检查与鉴权
    S->>S: 优化器按代价选执行路径
    S->>I: 执行器按计划调用引擎接口
    I->>P: 按页号查找索引页/数据页
    P-->>I: 命中返回（未命中则从磁盘读入）
    I-->>S: 返回可见记录
    S-->>J: 投影列并返回结果集
```

各环节的核心职责如下：
- **连接层**：管理 TCP 连接、身份认证与权限校验。生产上连接池耗尽时，线程卡在客户端等连接，Server 层根本收不到这条 SQL。
- **分析器与预处理器**：词法/语法分析把 SQL 文本拆成语法树；预处理器校验表名、列名是否存在以及当前用户是否有权限。如果把 `status` 拼成 `state_missing`，在这一步就会报错 1054，根本不会进入执行阶段。
- **优化器**：MySQL 的优化器是**基于代价（Cost-Based）**的，它会估算全表扫描、不同索引查找、不同连接顺序的 CPU 与 I/O 代价，挑出总代价最低的方案。正因为依赖统计信息估算代价，统计过旧或数据偏斜时，优化器可能选错索引（第 10 章专门拆解）。
- **执行器**：按优化器生成的执行计划，循环调用存储引擎提供的读写接口取行、做剩余过滤（部分过滤可下推到引擎）并返回给客户端。MySQL 8.0 已经**彻底移除了查询缓存（Query Cache）**，因为表上任何一次写操作都会让整张表的缓存失效，高并发下反而成为锁竞争瓶颈。

排查“查不到订单”时，至少要把三种情况分开：列名/语法报错（分析阶段失败）、查询正常跑完返回 0 行（业务无数据或条件不对）、连接池拿不到连接超时（请求根本没到数据库）。

<!--lab:my-pipeline-->

### 3.2 存储引擎对比与为什么 InnoDB 不能 O(1) 算 `COUNT(*)`

MySQL 采用插件式存储引擎架构，引擎是按**表**指定的。先核对实验库两张表的引擎和索引统计：

```sql
SHOW ENGINES;
SELECT table_name, engine, table_rows, data_length, index_length
FROM information_schema.tables
WHERE table_schema = DATABASE() AND table_name IN ('stock', 'orders');
SHOW INDEX FROM orders;
```

注意：`information_schema.tables` 里的 `table_rows` 和 `SHOW INDEX` 里的 `Cardinality` 都是 InnoDB 通过采样**估算**出来的，绝不能拿去和财务对账。

| 业务核心问题 | InnoDB（默认） | MyISAM |
|---|---|---|
| 扣库存成功、写订单失败能撤回吗 | 支持事务与回滚 | 不支持事务，第一步改完就落盘了 |
| 并发修改不同商品会互相堵死吗 | 支持行级锁，高并发友好 | 写操作需要表级锁，吞吐骤降 |
| 主键索引叶子节点存什么 | 完整的表数据行（聚簇索引） | 数据行的物理地址指针（非聚簇） |
| 支持外键约束吗 | 支持 | 不支持 |
| 机器断电崩溃怎么办 | 靠 redo/undo 日志自动崩溃恢复 | 容易表损坏，需手工修复 |
| 不带 `WHERE` 的 `COUNT(*)` | 必须扫描索引逐行统计 | 直接读表头保存的行数计数器，O(1) |

**为什么 InnoDB 不像 MyISAM 那样直接存一个总行数变量？**
核心原因就是 **MVCC（多版本并发控制）**。在 InnoDB 里，同一时刻可能有多个并发事务在跑：事务 A 看到表里有 10000 行，事务 B 刚插入 1 行还没提交（自己看到 10001 行），事务 C 刚删掉 2 行但还没提交。因为**不同事务在同一时刻应该看到的“正确行数”本来就不一样**，数据库根本无法用一个全局静态数字同时满足所有人。所以 InnoDB 执行 `SELECT COUNT(*)` 时，只能老老实实把当前事务可见的行一行行数出来（优化器会挑一棵体积最小的二级索引树去扫，减少 I/O，详见第 10 章）。

> 迁移老系统时一定要用 `SHOW CREATE TABLE` 核实每张表的真实引擎。如果库存表是 InnoDB、订单表是 MyISAM，同一事务里双写失败后执行 `ROLLBACK`，库存会回滚，但订单已经永久留在 MyISAM 表里，直接造成坏账。

#### 字符集与排序规则：请求号唯一索引里的隐藏坑

字符集（Charset）决定“能存哪些字符以及怎么编码”，排序规则（Collation）决定“怎么比较两个字符串是否相等”。在 `orders` 表里我们给 `request_id` 选了 `ascii_bin`，但即便是带 `_bin` 的排序规则，也藏着一个极易踩雷的细节——**尾随空格（PAD SPACE vs NO PAD）**：

```sql
SELECT collation_name, pad_attribute
FROM information_schema.collations
WHERE collation_name IN ('ascii_bin', 'utf8mb4_bin', 'utf8mb4_0900_ai_ci', 'utf8mb4_0900_bin');

SELECT _ascii'R7' COLLATE ascii_bin = _ascii'r7' AS diff_case,
       _ascii'R7' COLLATE ascii_bin = _ascii'R7 ' AS ascii_tail_space,
       _utf8mb4'R7' COLLATE utf8mb4_0900_ai_ci = _utf8mb4'r7' AS ci_folded,
       _utf8mb4'R7' COLLATE utf8mb4_0900_bin = _utf8mb4'R7 ' AS bin900_tail_space;
```

结果依次是 `0, 1, 1, 0`！
- `ascii_bin` 区分大小写（`'R7' <> 'r7'`），但它是 `PAD SPACE` 规则，比较时会忽略末尾空格，所以 `'R7'` 和 `'R7 '` 会被唯一索引判成**重复键（1062）**，尽管 `VARCHAR` 会把空格原样存下来。
- MySQL 8.0 默认的 `utf8mb4_0900_ai_ci` 不区分大小写和重音；而 `utf8mb4_0900_bin` 则是 `NO PAD`，尾随空格也会被区分开。
- 另一个常见坑是 **`NULL` 与唯一索引**：在 MySQL 里，唯一索引允许存入多条包含 `NULL` 的记录（因为 `NULL = NULL` 不是 TRUE）。如果 `request_id` 忘了加 `NOT NULL`，漏传请求号时唯一索引就会彻底形同虚设。因此接口层必须做严格的格式、长度和去空格校验，数据库层配 `NOT NULL`。详见[字符集与 `_bin` 排序规则](https://dev.mysql.com/doc/refman/8.0/en/charset-binary-collations.html)。

### 3.3 InnoDB 内存核心：Buffer Pool 与数据页流转

磁盘读写以**页（Page）**为单位，InnoDB 默认页大小是 **16 KiB**（看 `@@innodb_page_size`）。即使你只想查 `id = 101` 这一行，InnoDB 也会把包含它的整个 16 KiB 数据页从磁盘读入内存的 **Buffer Pool（缓冲池）**。同页里相邻的 102、103 也顺便进了内存，下次访问直接命中内存，省去磁盘 I/O。

```mermaid
flowchart LR
    %% narrow: TD
    Q[定位目标页号] --> H{页在 Buffer Pool?}
    H -->|命中| B[直接读写内存页]
    H -->|未命中| F[从磁盘表空间加载页]
    F --> B
    B --> R[读取并返回可见行]
    B --> W[修改内存页变为脏页]
    W --> D[后台线程异步刷盘]
    D --> F2[写回磁盘表空间]
```

关于 Buffer Pool 有四个面试和调优必懂的概念：
1. **脏页（Dirty Page）≠ 脏读（Dirty Read）**：内存里被改过、比磁盘上更新的页叫脏页，它只是“还没刷回磁盘”，跟事务隔离里的“读到未提交数据”完全不是一回事。
2. **改进的 LRU 淘汰机制（防缓存污染）**：如果用朴素 LRU，后台一条全表扫描报表会把所有热数据页全部挤出内存。InnoDB 把 LRU 链表分成 **young 区（约 5/8，存热页）** 和 **old 区（约 3/8，存新加载的页）**，新读进来的页先挂在 old 区头部，只有存活超过 `innodb_old_blocks_time`（默认 1000 ms）后再次被访问，才会晋升到 young 区，从而大幅降低大扫描对前台热点查询的冲击。
3. **Change Buffer（写缓冲）**：当更新一条**非唯一二级索引**记录且目标索引页不在 Buffer Pool 里时，InnoDB 不必立刻把整页从磁盘随机读出来，而是先把变更记在 Change Buffer 里，等以后这个页真正被读进内存时再合并（Merge），把随机写变成批量合并。注意：**唯一索引不能用 Change Buffer**，因为插入时必须立刻读页检查唯一性。
4. **查看 Buffer Pool 命中率**：

```sql
SHOW GLOBAL STATUS WHERE Variable_name IN (
  'Innodb_buffer_pool_read_requests',
  'Innodb_buffer_pool_reads',
  'Innodb_buffer_pool_pages_dirty'
);
SELECT id, status FROM orders WHERE user_id = 7 AND request_id = 'a';
SELECT id, status FROM orders WHERE user_id = 7 AND request_id = 'a';
SHOW GLOBAL STATUS WHERE Variable_name IN (
  'Innodb_buffer_pool_read_requests',
  'Innodb_buffer_pool_reads',
  'Innodb_buffer_pool_pages_dirty'
);
```

- `Innodb_buffer_pool_read_requests`：逻辑读总次数（向 Buffer Pool 要页的次数）。
- `Innodb_buffer_pool_reads`：物理读次数（Buffer Pool 里没找到，被迫去磁盘读的次数）。
- `Innodb_buffer_pool_pages_dirty`：当前脏页数量。

在一段独立观察窗口内，用两次快照的差值计算命中率：
$$\text{命中率} = 1 - \frac{\Delta \text{reads}}{\Delta \text{read\_requests}}$$
线上 OLTP 核心库通常期望命中率在 99% 以上。如果发现物理读突然飙升，优先查是不是有大查询扫表或工作集超出了 `innodb_buffer_pool_size`。

<!--lab:my-pool-->

### 3.4 慢请求排查：先拆分耗时，再找对应线程

一次下单接口耗时 100 ms，并不意味着 SQL 跑了 100 ms。如果连接池排队等了 80 ms、数据库往返执行 15 ms、Java 序列化 5 ms，你就算把 SQL 优化到 0 ms，接口也还是 85 ms。更常见的一种隐蔽慢是**拿着数据库连接去调外部 HTTP 接口**：假设连接池只有 10 个连接，每个请求原本持有连接 50 ms（每秒能撑 200 次），只要在还连接之前多等了 30 ms 外部 RPC，单次持有变成 80 ms，连接池上限立刻跌到 125 QPS，大量请求会在客户端排起长队，而数据库监控看起来却风平浪静。

怎么确认服务端到底跑了多久？可以用 `CONNECTION_ID()` 关联 `performance_schema.events_statements_history`：

```sql
-- 在会话 A 执行，记下连接号
SELECT CONNECTION_ID() AS app_conn;
SELECT /* forge_trace_a */ id AS trace_order, qty * price_cent AS cents
FROM orders WHERE user_id = 7 AND status = 'NEW' ORDER BY id;
```

然后在会话 B 把 `@app_conn` 换成刚记下的数字（需开启对应 consumer 权限）：

```sql
SET @app_conn = 123;
SELECT e.thread_id, e.event_id, e.sql_text, e.rows_sent, e.rows_examined,
       e.mysql_errno, ROUND(e.timer_wait / 1000000000, 3) AS elapsed_ms
FROM performance_schema.events_statements_history e
JOIN performance_schema.threads t ON t.thread_id = e.thread_id
WHERE t.processlist_id = @app_conn
ORDER BY e.event_id DESC LIMIT 8;
```

对照 `sql_text` 找到带 `trace_order` 的那条记录：
- `timer_wait` 单位是皮秒，除以 `10^9` 就是毫秒。如果这里只有 0.5 ms，客户端却耗时 80 ms，问题大概率在连接池排队、网络或结果集消费，而不是缺索引。
- `rows_sent` 是返回行数，`rows_examined` 是 Server 层检查行数；如果后者远大于前者，说明查询过滤效率低，该去优化索引了。
- `mysql_errno` 非 0 时说明语句本身报错了（比如 1054 列不存在），如果业务层把异常吞掉返回了空列表，靠这里能抓出真相。

---

## 4. 索引与 B+ 树

### 4.1 为什么 InnoDB 选择 B+ 树

假设订单表涨到 1000 万行，你要查 `id = 105` 的订单。如果一页一页从头扫，最坏要读完整个表。更聪明的办法是把每一页的“最小主键 + 页号”抽出来做成目录页；目录页自己装不下时，再给目录建上一级目录，直到最顶层只剩一页（根节点）。所有真正的数据都落在最底层的叶子页，且叶子页之间用双向链表串起来——这就是 **B+ 树**。

```mermaid
flowchart TB
    R[根页] --> I[左目录页]
    R --> J[右目录页]
    I --> A[101 ~ 103]
    I --> B[104 ~ 106]
    J --> C[107 ~ 109]
    J --> D[110 ~ 112]
    A <--> B
    B <--> C
    C <--> D
```

对比另外两种常见数据结构，就能明白 B+ 树赢在哪：
- **为什么不用二叉树（红黑树 / AVL）？** 每个节点最多分 2 路，1000 万行树高要超过 23 层，每往下一层都可能触发一次随机磁盘 I/O，太慢了。B+ 树一页 16 KiB 能塞下几百上千个子指针（高扇出），3 层就能扛住千万级数据。
- **为什么不用哈希表？** 哈希查单个等值（`WHERE id = 105`）很快，但一遇到范围查询（`WHERE created_at BETWEEN ...`）或排序（`ORDER BY created_at DESC`），哈希桶之间没有顺序关系，只能退化回全表扫描。而 B+ 树查范围只需要定位起点 105，顺着叶子双向链表往后扫到 108 就停。

<!--lab:my-seek-->

把单个 16 KiB 叶子页放大看，页内记录并不是按物理字节顺序紧挨着排死的，而是通过单向指针按主键逻辑有序串起来。为了不用在页内从头遍历几十上百条记录，页尾部维护了一个**页目录（Page Directory）**，每 4~8 条记录分一组，记录各组最大记录的偏移量（槽位 Slot）。页内查找时，先在页目录上做**二分查找**定位到目标槽位，再沿着该组内的短链表比较几下就找到目标行。页内查找纯属内存 CPU 计算，真正花时间的是“换页”（如果目标页不在 Buffer Pool 里，就要读磁盘）。另外，超长的 `TEXT`/`BLOB`/`VARCHAR` 字段可能会存到溢出页（Off-page），聚簇叶子只留前缀和页指针。

<!--lab:my-directory-->

### 4.2 手算 B+ 树高度与页分裂代价

面试常问“一张千万行的表，B+ 树大概几层？”其实自己三行算术就能推出来。
假设一页 16 KiB（16384 字节），扣掉页头、页尾和预留填充空间后，可用空间按 **14000 字节**算：
- **非叶子节点（目录页）**：每条目录项存“主键值（8 字节 BIGINT）+ 子页指针（6 字节）+ 记录头开销”，按 **20 字节**估算，一页扇出约 `14000 / 20 = 700`。
- **叶子节点（数据页）**：假设每行订单平均占 **200 字节**，一页大约存 `14000 / 200 = 70` 行。

| 树高（含根节点） | 最多叶子页数 | 估算可存行数 |
|---|---:|---:|
| 1 层 | 1 | 70 |
| 2 层 | 700 | 49,000 |
| 3 层 | 700 × 700 = 490,000 | 34,300,000 |

反推 1000 万行订单：需要 `ceil(10,000,000 / 70) = 142,858` 个叶子页；上一层目录页需要 `ceil(142,858 / 700) = 205` 页；最顶层 1 个根页完全装得下 205 个入口——**正好 3 层**！如果单行变宽到 400 字节（每页 35 行），3 层容量也仍有约 1715 万行。并且**3 层不等于每次查都要 3 次磁盘 I/O**：根页和大部分目录页常驻 Buffer Pool，很多时候一次点查只需要 0~1 次物理读。

<!--lab:my-height-->

理解了页容量，就秒懂**为什么推荐用单调递增主键（如自增或趋势递增雪花 ID），而不推荐随机 UUID 做主键**：
- **顺序追加**：新订单总是插到最右边的叶子页，写满后再申请新页，页面填充率高、局部性好（只在极高并发下要注意最右页的插入锁争用）。
- **随机插入（UUID）**：新主键落在已写满的中间页，被迫触发**页分裂（Page Split）**——申请新页、把一半数据搬过去、更新父页目录，极端情况还会连锁分裂到根节点。这会导致大量随机磁盘 I/O、页内出现 30%~50% 的空间碎片，还会让所有二级索引体积膨胀。

<!--lab:my-split-->

### 4.3 聚簇索引、二级索引、回表与覆盖索引

InnoDB 的表数据本身就是按主键组织的一棵 B+ 树，叫做**聚簇索引（Clustered Index）**。选主键的优先级是：显式 `PRIMARY KEY` → 第一个所有列都 `NOT NULL` 的 `UNIQUE` 索引 → InnoDB 自动生成的 6 字节隐藏 `DB_ROW_ID`。

其余自己建的索引（如 `uq_request`、`ix_feed`）都是**二级索引（辅助索引）**。二级索引的叶子节点**不存整行数据，只存“索引列值 + 对应的主键值”**（如果索引里已经显式包含了主键列，InnoDB 不会重复存两遍）。

```mermaid
flowchart LR
    %% narrow: TD
    K[user_id=7, request_id='a'] --> U[uq_request 二级索引]
    U --> P[拿到主键 id=101]
    P --> O[只查 id：覆盖索引直接返回]
    P --> C[查 price_cent：回表查聚簇索引]
    C --> V[取出完整行并返回单价]
```

跑三条 `EXPLAIN` 对比一下：

```sql
EXPLAIN SELECT id FROM orders WHERE user_id = 7 AND request_id = 'a';
EXPLAIN SELECT id, price_cent FROM orders WHERE user_id = 7 AND request_id = 'a';
EXPLAIN SELECT id, price_cent FROM orders WHERE id = 101;
```

- 第一条只需要 `id`，`uq_request` 的叶子节点里正好带着主键 `id`，不用再去查聚簇索引，这叫**覆盖索引（Covering Index）**，`EXPLAIN` 的 `Extra` 会出现 `Using index`。
- 第二条还要 `price_cent`，二级索引里没有，只能拿着 `id = 101` 再去聚簇索引查一遍，多一次随机查树，这叫**回表**。
- 第三条直接走聚簇索引主键，一步到位。

> **两个容易被忽略的细节**：
> 1. **主键越宽，所有二级索引一起变胖**：假设表有 5 个二级索引、1000 万行，把主键从 8 字节 BIGINT 换成 36 字节字符串 UUID，仅二级索引叶子层就会凭空多出 `(36 - 8) × 5 × 10,000,000 = 1.4 GB` 的空间，Buffer Pool 能缓存的热页数直线下降。
> 2. **`Using index` 不代表绝对零回表**：因为二级索引叶子上没有存 MVCC 的事务版本号，如果该索引页最近被修改过（页头 `PAGE_MAX_TRX_ID` 大于当前事务的 ReadView 上界）或记录带有删除标记，InnoDB 依然要回表去聚簇索引核实可见性（第 7 章详讲）。

<!--lab:my-cover-->

### 4.4 联合索引与最左前缀原则

联合索引本质上是按列的声明顺序做**字典序排序**。把 `ix_feed(user_id, created_at, id, status)` 里的 5 条样本按顺序摊开看：

```text
user_id | created_at  | id  | status
--------+-------------+-----+----------
7       | 05-01 09:00 | 101 | PAID
7       | 05-02 10:00 | 102 | NEW
7       | 05-03 08:00 | 104 | CANCELLED
7       | 05-03 08:00 | 105 | NEW
8       | 05-02 11:00 | 103 | PAID
```

先按 `user_id` 排，`user_id` 相同再按 `created_at` 排，时间相同再按 `id` 排，最后按 `status` 排。

现在查“用户 7 在 5 月 2 日到 3 日的待支付订单，按时间倒序”：

```sql
SELECT id, created_at, status
FROM orders
WHERE user_id = 7
  AND created_at >= '2026-05-02'
  AND created_at <  '2026-05-04'
  AND status = 'NEW'
ORDER BY created_at DESC, id DESC;
```

用字典序一眼就能看明白引擎是怎么走的：
1. `user_id = 7`：直接定位到用户 7 的连续区间。
2. `created_at >= '05-02' AND created_at < '05-04'`：在用户 7 的区间里框出 `[102, 104, 105]` 这一小段（用半开区间 `< '05-04'` 能完美覆盖 3 日 `23:59:59.999999` 的微秒精度）。
3. 为什么 `status = 'NEW'` 不能继续缩小索引扫描范围？因为在 102~105 这段里，`created_at` 和 `id` 在变化，`status` 是乱序的（`NEW → CANCELLED → NEW`），引擎没法跳过 104 直接停下来，只能逐条扫完并顺手过滤掉 104。但别把这背成“范围查询后面的列完全失效”——这里 `status` 依然参与了**索引过滤和覆盖**，只是不能用来定界。
4. 换成 `WHERE a = 7 AND b IN (2, 3) AND c = 5` 时，`IN` 会被拆成 `(7, 2, 5)` 和 `(7, 3, 5)` 两个等值区间，**`c` 依然能走索引定位**！

| 查询条件与排序 | 在 `ix_feed(user_id, created_at, id, status)` 上的利用情况 |
|---|---|
| `WHERE user_id = 7` | 精准定位用户段，段内天然按 `(created_at, id)` 有序 |
| `WHERE created_at >= ...`（缺首列） | 无法单段范围定位（若索引比表窄，可能全索引扫描，或在首列基数极低时触发 MySQL 8.0 跳跃扫描 Skip Scan） |
| `WHERE user_id = 7 ORDER BY created_at DESC, id ASC` | 反向扫描会同时反转两列方向，混合升降序无法直接利用该索引避免排序（MySQL 8.0 可建降序索引解决） |
| `WHERE user_id IN (7, 8) ORDER BY created_at DESC` | 各用户段内有序，但跨用户全局无序，需要额外排序或归并 |

<!--lab:my-prefix-->

#### 两个实战极易踩的联合索引坑

**坑一：`OR` 漏写括号导致越权，以及行构造器范围优化**
导出用户 7 在 `2026-05-03 08:00`、订单 104 之后的下一页订单，下面两种写法语义等价，都只返回 105：

```sql
SET @boundary = CAST('2026-05-03 08:00:00.000000' AS DATETIME(6));

-- 写法 A：行构造器（MySQL 8.0 支持直接转化为索引范围起点）
SELECT id FROM orders
WHERE user_id = 7 AND (created_at, id) > (@boundary, 104)
ORDER BY created_at, id;

-- 写法 B：等价展开（注意外层括号绝对不能漏！）
SELECT id FROM orders
WHERE user_id = 7 AND (created_at > @boundary OR (created_at = @boundary AND id > 104))
ORDER BY created_at, id;
```

如果把写法 B 的外层括号漏掉，写成 `WHERE user_id = 7 AND created_at > ... OR created_at = ... AND id > 100`，由于 `AND` 优先级高于 `OR`，右半边会失去 `user_id = 7` 的保护，直接把**用户 8 的订单 103** 捞出来返回给用户 7，酿成越权事故！

**坑二：二级索引末尾自带主键，就能省掉显式 `id` 吗？**
有人觉得 InnoDB 二级索引叶子会自动附带主键 `id`，于是把 `ix_feed(user_id, created_at, id, status)` 简写成 `(user_id, created_at, status)`。跑下面这个 3 行小表就能拆穿错觉：

```sql
CREATE TEMPORARY TABLE tie_lab (
  id BIGINT PRIMARY KEY, u BIGINT NOT NULL, t DATETIME(6) NOT NULL,
  st VARCHAR(12) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  KEY tail_key(u, t, st), KEY middle_key(u, t, id, st)
) ENGINE=InnoDB;
INSERT INTO tie_lab VALUES
 (1,7,@boundary,'NEW'),(2,7,@boundary,'CANCELLED'),(3,7,@boundary,'NEW');

-- tail_key 实际排序是 (u, t, st, id)：CANCELLED(2) 会插在 NEW(1) 和 NEW(3) 前面！
EXPLAIN SELECT id, st FROM tie_lab FORCE INDEX(tail_key) WHERE u = 7 ORDER BY t, id;
EXPLAIN SELECT id, st FROM tie_lab FORCE INDEX(middle_key) WHERE u = 7 ORDER BY t, id;
DROP TEMPORARY TABLE tie_lab;
```

`tail_key` 的实际物理顺序是 `(u, t, st, id)`，因为中间夹了一个 `st`，查 `ORDER BY t, id`（不固定 `st`）时顺序被打乱，必须走 `Using filesort`；而 `middle_key` 直接按 `(u, t, id)` 排好，零排序直接出结果。设计索引时，把索引完整列序（含尾部扩展主键）写出来，划掉等值固定列，剩下的顺序必须和 `ORDER BY` 完全吻合。

### 4.5 索引条件下推（ICP）到底省了什么

把上面的查询多加一个不在索引里的列 `price_cent`：
`SELECT id, price_cent FROM orders WHERE user_id=7 AND created_at>='2026-05-02' AND created_at<'2026-05-04' AND status='NEW';`

在没有 **ICP（Index Condition Pushdown）** 的老版本里，引擎按 `(user_id, created_at)` 扫出 102、104、105 三条记录后，会先把 3 条**全部回表**查出整行交给 Server 层，Server 层一看 104 是 `CANCELLED` 再扔掉——白白回了一次表。
开启 ICP 后，Server 层把 `status = 'NEW'` 这个条件**下推给 InnoDB 引擎**：引擎在二级索引叶子上顺眼一看 104 的 `status` 不对，直接跳过，只对 102 和 105 回表取 `price_cent`！

```mermaid
flowchart TD
    A[二级索引范围内扫出 102、104、105] --> B{ICP：在索引内检查 status='NEW'}
    B -->|不符| C[直接跳过 104，免回表]
    B -->|符合| D{需要索引外列?}
    D -->|是| E[只对 102、105 回表取 price_cent]
    D -->|否| F[覆盖索引直接返回]
```

把四种方案的开销放在同一张表里对比，一目了然：

| 方案 | 二级索引扫描条目 | 回表次数 | 返回行数 |
|---|---:|---:|---:|
| 原索引 + 要 `price_cent` + 关闭 ICP | 3 | 3 | 2 |
| 原索引 + 要 `price_cent` + 开启 ICP | 3 | 2 | 2 |
| 原索引 + 不要 `price_cent`（覆盖索引） | 3 | 0 | 2 |
| 换索引 `(user_id, status, created_at, id)` + 要 `price_cent` | 2 | 2 | 2 |

可以在当前会话里开关 ICP 实测 `Extra` 里的 `Using index condition` 变化：

```sql
SET @saved_switch = @@session.optimizer_switch;
SET SESSION optimizer_switch = 'index_condition_pushdown=on';
EXPLAIN SELECT id, price_cent FROM orders FORCE INDEX(ix_feed)
WHERE user_id = 7 AND created_at >= '2026-05-02'
  AND created_at < '2026-05-04' AND status = 'NEW';
SET SESSION optimizer_switch = 'index_condition_pushdown=off';
EXPLAIN SELECT id, price_cent FROM orders FORCE INDEX(ix_feed)
WHERE user_id = 7 AND created_at >= '2026-05-02'
  AND created_at < '2026-05-04' AND status = 'NEW';
SET SESSION optimizer_switch = @saved_switch;
```

<!--lab:my-icp-->

### 4.6 常见“索引失效”拆解与微秒级游标边界

面试常背“索引失效的 N 种情况”，其实底层原因只有一条：**你写的条件破坏了 B+ 树里原本的字典有序性，引擎没法直接二分定位起点**。

1. **在索引列上做函数或算术运算**：`WHERE user_id = 7 AND YEAR(created_at) = 2026`，引擎看不到原始时间边界，无法在 `created_at` 上走范围定位；改成 `created_at >= '2026-01-01' AND created_at < '2027-01-01'` 立刻恢复。
2. **隐式类型转换**：字符串列和数字比较（如 `WHERE request_id = 123`）。在 MySQL 里字符串与数字比较会把字符串转为浮点数，`SELECT '01' = 1` 结果是 `1`！多个不同字符串（`'1'`、`'01'`、`'1a'`）都能转成 `1`，破坏了原有字符串索引的排序，导致无法走索引定位，还可能查错数据。
3. **前导通配符 `LIKE '%ab'`**：不知道开头字符，没法按字典序定位；只有 `LIKE 'ab%'` 能走范围查找。
4. **`OR` 两侧未都命中索引**：一侧有索引、另一侧要全表扫描时，优化器往往直接放弃索引走全表。把 `OR` 改写成 `UNION ALL` 时要小心同一行同时满足两支导致重复。

最后补充一个工程里极其隐蔽的**微秒精度截断坑**：`orders.created_at` 是 `DATETIME(6)`，假设用户 7 在 `2026-05-03 08:00:00.000003` 新下了一单（编号 `99`），上一页最后一条是它。如果你的 Java DTO 或前端 JSON 把游标时间截断到了整秒 `'2026-05-03 08:00:00'`，那么下一页查询 `created_at < @cut OR (created_at = @cut AND id < 99)` 会直接把同一秒里编号为 `104` 和 `105` 的旧订单**全部跳过漏掉**！游标分页必须无损往返完整微秒精度和唯一决胜键。

---

## 5. 事务与 ACID

### 5.1 从转账题到下单扣库存

经典的银行转账题里，甲扣 100、乙加 100，如果两条 SQL 各自自动提交，第一条成功、第二条失败，钱就凭空消失了。在我们的商城里，**可售库存 `stock.available` 就是甲，订单占用 `orders.qty` 就是乙**。

先跑一遍完整的下单事务预演（末尾用 `ROLLBACK` 保持基线干净，真实业务走 `COMMIT`）：

```sql
START TRANSACTION;
UPDATE stock
SET available = available - 2, ver = ver + 1
WHERE sku = 10 AND available >= 2;
SELECT ROW_COUNT() AS deducted;
INSERT INTO orders
 (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (106,7,'e',10,2,19900,'NEW','2026-05-04 10:00');
SELECT available, ver FROM stock WHERE sku = 10;
ROLLBACK;
SELECT available, ver FROM stock WHERE sku = 10;
SELECT COUNT(*) FROM orders WHERE id = 106;
```

`ROW_COUNT()` 返回 1（Java 里直接看 `PreparedStatement.executeUpdate()` 返回值），回滚前看到库存变 0、版本变 1；回滚后库存恢复为 2、版本归 0，订单 106 消失。如果把数量改成 3（超过现有库存 2），`UPDATE` 不会报错，而是静默返回 `ROW_COUNT() = 0`——**SQL 没抛异常不代表业务成功**，程序必须检查影响行数，不为 1 就回滚并返回缺货（同时参数层必须校验 `qty > 0`，否则传负数就成了给库存加钱）。

<!--lab:my-transfer-->

### 5.2 ACID 各自靠什么兜底

| 性质 | 订单场景里的白话解释 | InnoDB 底层靠什么实现 |
|---|---|---|
| **原子性（A）** | 扣库存成功但写订单失败，要么全成、要么全撤 | **undo log**（失败时按反向操作回滚） |
| **一致性（C）** | 任何合法提交后，库存守恒式依然成立 | 数据库约束（PK/UK/FK/CHECK）+ **正确的业务代码协议** |
| **隔离性（I）** | 并发下单或对账时，彼此怎么互不干扰 | **MVCC（读写不阻塞）+ 锁机制（写写互斥）** |
| **持久性（D）** | 返回下单成功后机器突然断电，订单不会丢 | **redo log + 刷盘策略（双 1）** |

特别注意 **C（一致性）**：原子性保证不了业务一致性。如果你的代码把扣 2 件错写成扣 1 件，却插了一张买 2 件的订单，数据库会非常“原子”地把这笔错账一起提交上去。所以 C 是最终目标，A、I、D 是数据库给你的底层工具，业务协议必须自己写对。

### 5.3 并发扣库存：丢失更新与两种防超卖写法

先看一个经典的**双会话丢失更新（Lost Update）**反例。键盘只剩 2 把，A 和 B 两个线程同时来买 2 把。如果业务写成“先 `SELECT` 出来在 Java 里算完，再 `UPDATE` 写回去”：

| 时刻 | 会话 A（买 2 把） | 会话 B（买 2 把） | 数据库真实 `available` |
|---|---|---|---|
| T1 | `SELECT available` → 读到 2 | | 2 |
| T2 | Java 算出 `2 - 2 = 0` | `SELECT available` → 也读到 2 | 2 |
| T3 | `UPDATE stock SET available = 0 WHERE sku = 10`（加 X 锁） | Java 也算出 `2 - 2 = 0` | 0（未提交） |
| T4 | 插入订单 106，`COMMIT`（释放锁） | `UPDATE stock SET available = 0 WHERE sku = 10`（等锁） | 0（已提交） |
| T5 | | 拿到锁，执行 `SET available = 0`，命中 1 行！插入订单 107，`COMMIT` | **0（但卖出了 4 把！）** |

行锁确实让 A 和 B 排队执行了，但挡不住 B 用过期的旧值算出常量 `0` 去覆盖！

**正确写法一：条件更新（把判断和扣减合成一条原子 SQL）**
```sql
UPDATE stock SET available = available - 2, ver = ver + 1
WHERE sku = 10 AND available >= 2;
```
这条 `UPDATE` 会先对 `sku = 10` 的**当前最新记录**加排他锁（当前读），在锁内检查 `available >= 2`。A 扣成 0 提交后，B 拿到锁看到最新余量已是 0，条件不成立，`ROW_COUNT()` 返回 0，彻底杜绝超卖。高并发下这是最简洁高效的方案。

**正确写法二：乐观锁（CAS 版本号 `ver`）**
适合后台运营编辑场景（打开页面看到 `ver = 0`，提交时必须保证期间没人动过这条记录）：

```sql
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND ver = 0 AND available >= 1;
SELECT ROW_COUNT(); -- 返回 1，此时 ver 变成 1
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND ver = 0 AND available >= 1;
SELECT ROW_COUNT(); -- 返回 0，即使还有余量也拒绝过期修改
ROLLBACK;
```

乐观锁不用长时间持锁，但要求**所有写路径都必须递增 `ver`**，且冲突高时重试率会上升。切忌拿着 `SELECT ... FOR UPDATE` 的数据库锁去等待用户点击确认按钮。

<!--lab:my-stock-->

### 5.4 最危险的分支：1062 重复键只回滚单条语句！

在交互客户端逐句跑下面这段代码，感受一个线上极容易丢库存的坑（用户 7 的请求号 `'d'` 已经存在订单 105）：

```sql
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND available >= 1;
INSERT INTO orders
 (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (106,7,'d',10,1,19900,'NEW','2026-05-04 11:00');
-- 这里触发 uq_request 唯一键冲突，报错 1062！
SELECT available FROM stock WHERE sku = 10; -- 注意：这里读到的是 1，不是 2！
ROLLBACK;
SELECT available FROM stock WHERE sku = 10; -- 显式回滚后才恢复成 2
```

**核心结论**：在 InnoDB 里，遇到普通唯一键冲突（错误码 **1062**）时，**数据库默认只回滚出错的那一条 `INSERT` 语句，前面已经执行成功的 `UPDATE stock` 依然留在这个事务里！** 如果你的 Java 代码 `catch` 住了 1062 异常，觉得“哦，重复请求，直接正常返回成功吧”，外层事务顺手一 `COMMIT`，就会酿成最诡异的线上事故——**表里没有任何重复订单，但库存凭空少了一把**！

完整的幂等下单状态机必须这样设计：

```mermaid
flowchart TD
    A[校验参数] --> B[条件扣减库存]
    B -->|命中 1 行| C[插入订单]
    B -->|命中 0 行| R[完整回滚事务]
    C -->|1062 冲突| R
    C -->|成功| D[COMMIT]
    R --> E[主库新事务按 user_id+request_id 回查]
    D -->|提交回执丢失| E
    D -->|收到成功| F[返回订单]
    E --> G{查到原订单?}
    G -->|存在且参数一致| F
    G -->|存在但参数不同| H[拒绝复用请求号]
    G -->|不存在| I[返回缺货或待确认]
```

注意两条关键细节：
1. **为什么扣减返回 0 行也要回查原请求号？** 因为先扣库存再插订单时，如果是最后两把键盘被第一次请求买空了，第二次重试进来连库存都扣不动（返回 0 行），如果不回查 `uq_request`，就会误把“已下单成功”答复成“库存不足”。
2. **保存点（`SAVEPOINT`）的边界**：一次买多件商品时，`ROLLBACK TO SAVEPOINT sp` 可以只撤销后半段操作，但要注意两件事：它**不会提前提交**前半段，且回滚到保存点后，InnoDB 已经拿到的部分行锁仍会保留到整个事务结束（见[保存点文档](https://dev.mysql.com/doc/refman/8.0/en/savepoint.html)）。整车要么全买要么全不买时，直接整笔 `ROLLBACK` 最干净。

### 5.5 取消与支付抢同一张单（状态机竞态）

订单 105 当前是 `NEW`。假如付款回调（会话 A）和用户点取消（会话 B）同时到达，怎么保证不会“既付了款又把库存退回去了”？核心是用条件状态迁移 `WHERE id = 105 AND status = 'NEW'`，谁抢到锁谁赢，输家看到 `ROW_COUNT() = 0` 立刻退出：

```sql
-- 会话 A（支付线程）
START TRANSACTION;
UPDATE orders SET status = 'PAID', paid_at = '2026-05-03 08:10'
WHERE id = 105 AND status = 'NEW'; -- 命中 1 行，持有 id=105 的排他锁

-- 会话 B（取消线程，RR 隔离级别）
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT status, paid_at FROM orders WHERE id = 105; -- 普通快照读，看到 NEW
UPDATE orders SET status = 'CANCELLED' WHERE id = 105 AND status = 'NEW'; -- 阻塞等待 A
```

现在让 **A 执行 `COMMIT;`**，B 解除阻塞后继续跑下面三句：

```sql
SELECT ROW_COUNT() AS cancelled;                       -- 0（输掉了竞争，绝不能加库存！）
SELECT status, paid_at FROM orders WHERE id = 105;     -- 还是 NEW！（RR 复用了旧快照）
SELECT status, paid_at FROM orders WHERE id = 105 FOR UPDATE; -- PAID, 08:10（当前读看到真相）
ROLLBACK;
```

（实验完在 A 执行 `UPDATE orders SET status='NEW', paid_at=NULL WHERE id=105 AND status='PAID' AND paid_at='2026-05-03 08:10';` 复原样本。）

这个实验揭示了工程里一个高频误区：B 的 `UPDATE` 返回 0 行后，如果紧接着在同一事务里做一次普通 `SELECT`，在 RR 下读到的竟然还是旧的 `NEW`！千万别以为“数据库抽风没执行”，先结束当前事务再开新读，或者直接相信 `ROW_COUNT() = 0` 的证据。另外，如果支付和取消都涉及操作 `orders` 和 `stock` 两张表，要提前检查加锁顺序，防止形成死锁（第 8 章详讲）。

### 5.6 JDBC 与 Spring `@Transactional` 常见坑

下面是一段精简、可直接编译运行的 JDBC 事务模板（操作 `forge_shop` 主库，演示如何区分 `NO_STOCK`、`DUPLICATE`、`UNKNOWN`）：

```java
import java.sql.*;

public class BuyOnce {
    static Connection open() throws SQLException {
        return DriverManager.getConnection(System.getenv("JDBC_URL"),
                System.getenv("JDBC_USER"), System.getenv("JDBC_PASSWORD"));
    }

    static String attempt(String key, int qty, boolean commit) throws SQLException {
        try (Connection c = open()) {
            c.setAutoCommit(false);
            boolean committing = false;
            try {
                try (PreparedStatement s = c.prepareStatement(
                        "UPDATE stock SET available=available-?, ver=ver+1 WHERE sku=10 AND available>=?")) {
                    s.setInt(1, qty);
                    s.setInt(2, qty);
                    if (s.executeUpdate() != 1) {
                        c.rollback();
                        return "NO_STOCK";
                    }
                }
                try (PreparedStatement s = c.prepareStatement(
                        "INSERT INTO orders (id,user_id,request_id,sku,qty,price_cent,status,created_at) " +
                        "VALUES (106,7,?,10,?,19900,'NEW',UTC_TIMESTAMP(6))")) {
                    s.setString(1, key);
                    s.setInt(2, qty);
                    if (s.executeUpdate() != 1) throw new SQLException("insert failed");
                }
                if (!commit) {
                    c.rollback();
                    return "DRY_RUN";
                }
                committing = true;
                c.commit();
                return "COMMITTED";
            } catch (SQLException ex) {
                if (committing) {
                    // commit() 已经发出但连接断了：服务端可能已提交，绝不能当失败处理！
                    return "UNKNOWN";
                }
                try {
                    c.rollback();
                } catch (SQLException rbEx) {
                    ex.addSuppressed(rbEx);
                    throw ex;
                }
                if (ex.getErrorCode() == 1062) return "DUPLICATE";
                throw ex;
            }
        }
    }
}
```

结合 Java 校招面试和真实项目，事务代码里最常踩的 **4 个致命坑** 一定要记牢：
1. **Spring `@Transactional` 默认不回滚受检异常（Checked Exception）**：`@Transactional` 默认只对 `RuntimeException` 和 `Error` 回滚。如果你的方法抛出 `IOException`、`SQLException` 或自定义继承自 `Exception` 的业务异常，Spring 会**直接把前面的扣库存提交掉**！务必显式写 `@Transactional(rollbackFor = Exception.class)`。
2. **异常在方法内部被 `try-catch` 吞掉**：比如捕获了 1062 `DuplicateKeyException` 后直接 `return` 而不抛出，Spring 代理完全不知道出了错，直接提交事务，前面扣掉的库存就彻底丢了。如果确实要捕获处理，要么把异常往上抛让外层新事务回查，要么调用 `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()`。
3. **同类内部自调用导致 `@Transactional` 失效**：Spring 声明式事务基于动态代理（JDK/CGLIB），在 `OrderService` 里由一个无事务方法直接 `this.createOrder()` 调用带 `@Transactional` 的方法，绕过了代理对象，注解完全不会生效。
4. **JDBC 在 `finally` 里盲目调 `c.setAutoCommit(true)`**：如果事务还没显式回滚，切换 `autocommit` 模式可能会隐式提交当前未完成的修改。归还连接池前必须确保已明确 `commit` 或 `rollback`，若回滚本身失败则应销毁该物理连接。此外，发 MQ 消息绝不能放在提交前（可能发出去后事务回滚），也不要提交后直接裸发（崩溃丢消息），应采用第 11 章的本地消息表。

---

## 6. 并发问题与隔离级别

### 6.1 五种并发异常与四种隔离级别

并发访问数据库时，如果缺乏隔离保护，会出现五种典型异常：

| 并发异常 | 通俗解释 |
|---|---|
| **脏读（Dirty Read）** | 读到了别人**还没提交**的修改，结果人家后来回滚了，你拿了个从未存在过的假数 |
| **不可重复读（Non-Repeatable Read）** | 同一个事务里两次读**同一行**，中间别人改完提交了，导致前后两次读到的值不一样 |
| **幻读（Phantom Read）** | 同一个事务里按**同一条件**查两次，中间别人插入或删除了符合条件的行，导致结果集成员变了 |
| **丢失更新（Lost Update）** | 两个事务读到同一个旧值各自计算，后写的人把先写的人的更新直接覆盖掉了 |
| **写偏差（Write Skew）** | 两个事务读到同一组数据，各自修改**不同的行**，单看每行都合法，合在一起破坏了跨行业务约束 |

SQL 标准和 InnoDB 提供了四种隔离级别（InnoDB 默认 **REPEATABLE READ**）：

| 隔离级别 | 脏读 | 不可重复读 | 幻读（快照读 / 当前读） | InnoDB 的实际行为 |
|---|---|---|---|---|
| **READ UNCOMMITTED (RU)** | 会 | 会 | 会 | 直接读最新内存记录，基本不用 |
| **READ COMMITTED (RC)** | 不会 | 会 | 会 | **每次普通 SELECT 都生成新的 ReadView**；通常不用间隙锁 |
| **REPEATABLE READ (RR)** | 不会 | 不会 | 快照读不会；当前读靠临键锁防插入 | **整个事务复用第一次普通 SELECT 生成的 ReadView** |
| **SERIALIZABLE** | 不会 | 不会 | 不会 | 显式事务内的普通 SELECT 自动转为 `FOR SHARE` 共享锁读，并发最低 |

> 提醒：`SET TRANSACTION ISOLATION LEVEL ...` 不带 `SESSION` 时只对**紧接着的下一笔事务**生效；带 `SESSION` 会影响当前连接后续所有事务，在连接池里千万别乱改以免污染别的请求。

### 6.2 双会话实验一：RU 脏读 vs RC 阻断脏读

打开会话 A 和会话 B（都先执行 `USE forge_shop;`），按下面时序表逐行执行：

| 步骤 | 会话 A（写库存） | 会话 B（读库存，先用 RU） | 观察结果 |
|---|---|---|---|
| 1 | `START TRANSACTION;`<br>`UPDATE stock SET available=0 WHERE sku=10;`（不提交） | | A 未提交，内存页已改为 0 |
| 2 | | `SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;`<br>`START TRANSACTION;`<br>`SELECT available FROM stock WHERE sku=10;` | B 读到 **0**（脏读！） |
| 3 | `ROLLBACK;` | | A 撤销修改，库存回到 2 |
| 4 | | `SELECT available FROM stock WHERE sku=10;`<br>`ROLLBACK;` | B 第二次读到 **2**，刚才的 0 凭空消失了 |

把步骤 2 的 `READ UNCOMMITTED` 换成 `READ COMMITTED` 重做一遍：步骤 2 里 B 读到的直接是 **2**，因为 RC 下普通读会沿 undo 版本链跳过 A 未提交的修改。如果 B 改成 `SELECT ... FOR UPDATE`，则会阻塞等待 A 结束。

<!--lab:my-isolation-->

### 6.3 双会话实验二：RC 不可重复读与 RR 幻读 5 步推演

这一轮 B 会真正提交一条新订单 106，实验结束后记得运行清理语句复原基线。

先看 **RC 下的不可重复读与集合变化**，再把 A 的隔离级别换成 **RR** 完整跑一遍，重点盯住第 4 步和第 5 步的区别：

| 步骤 | 会话 A（分别用 RC 和 RR 各测一轮） | 会话 B（正常下单并提交） | RC 下 A 的结果 | RR 下 A 的结果 |
|---|---|---|---|---|
| **1** | `SET TRANSACTION ISOLATION LEVEL ...;`<br>`START TRANSACTION;`<br>`SELECT available FROM stock WHERE sku=10;`<br>`SELECT id FROM orders WHERE user_id=7 AND status='NEW' ORDER BY id;` | | 库存 `2`<br>订单 `102, 105` | 库存 `2`<br>订单 `102, 105`（**此时建立 ReadView**） |
| **2** | | `START TRANSACTION;`<br>`UPDATE stock SET available=available-1, ver=ver+1 WHERE sku=10 AND available>=1;`<br>`INSERT INTO orders(id,user_id,request_id,sku,qty,price_cent,status,created_at) VALUES (106,7,'e',10,1,19900,'NEW','2026-05-04 10:00');`<br>`COMMIT;` | B 提交成功 | B 提交成功（A 的普通读没加锁，挡不住 B） |
| **3** | 再次执行普通快照读：<br>`SELECT available FROM stock WHERE sku=10;`<br>`SELECT id FROM orders WHERE user_id=7 AND status='NEW' ORDER BY id;` | | 库存变 **`1`**<br>订单变 **`102, 105, 106`**（不可重复读 + 幻行） | 库存仍是 **`2`**<br>订单仍是 **`102, 105`**（复用快照，无幻读） |
| **4** | 执行当前读（加锁读）：<br>`SELECT available FROM stock WHERE sku=10 FOR UPDATE;`<br>`SELECT id FROM orders WHERE user_id=7 AND status='NEW' ORDER BY id FOR UPDATE;` | | 库存 `1`<br>订单 `102, 105, 106` | 库存变 **`1`**<br>订单变 **`102, 105, 106`**！（当前读绕过快照读最新提交） |
| **5** | 再做一次普通读或 `UPDATE orders SET price_cent=19900 WHERE id=106;` 后再普通读，然后 `ROLLBACK;` | 清理样本：<br>`DELETE FROM orders WHERE id=106;`<br>`UPDATE stock SET available=2, ver=0 WHERE sku=10;` | 106 可见 | 仅 `FOR UPDATE` 不会替换原快照；但一旦 A **自己 `UPDATE` 了 106**，106 的 `DB_TRX_ID` 变成 A 自己，后续普通读也会突然多出 106！ |

```mermaid
sequenceDiagram
    participant A as 会话 A (RR)
    participant B as 会话 B (下单)
    A->>A: 第1步：普通读，建立 ReadView（无 106）
    B->>B: 第2步：扣库存并插入 106，COMMIT
    A->>A: 第3步：普通快照读，仍看不到 106
    A->>A: 第4步：FOR UPDATE 当前读，立刻看到 106
    A->>A: 第5步：若 A 更新了 106，普通读也会看到 106
```

面试被问“**InnoDB 的 RR 到底有没有完全解决幻读？**”时，用上面这个 5 步实验回答，滴水不漏：
1. **纯快照读（普通 `SELECT`）**：靠 MVCC 复用事务首次读的 ReadView，不会读到别人新插入的行，**不会幻读**。
2. **纯当前读（一开始就用 `FOR UPDATE` / `FOR SHARE`）**：靠 Next-Key Lock（记录锁 + 间隙锁）把范围锁死，别人根本插不进来，**也不会幻读**。
3. **唯独“先快照读、中间别人插入提交、后面自己当前读或 `UPDATE` 到新行”这种混用场景**：快照读挡不住别人插入，当前读或本事务更新后新行会突然冒出来，这正是 RR 下仍可能出现幻读的边界。

<!--lab:my-phantom-->

### 6.4 `START TRANSACTION` 何时建立快照？以及 RC 假账报表

很多人以为执行 `START TRANSACTION;` 那一瞬间，RR 的快照就已经定格了——**其实不是！**

做个小对照（复用上面的 B 下单 106 并清理）：

| 对比项 | 写法 A：`START TRANSACTION;` | 写法 B：`START TRANSACTION WITH CONSISTENT SNAPSHOT;` |
|---|---|---|
| T1（A） | 执行 `START TRANSACTION;`（**不执行任何 SELECT**） | 执行 `START TRANSACTION WITH CONSISTENT SNAPSHOT;` |
| T2（B） | 扣库存、插 106、`COMMIT` | 扣库存、插 106、`COMMIT` |
| T3（A） | 第一次执行 `SELECT available FROM stock WHERE sku=10;` | 第一次执行 `SELECT available FROM stock WHERE sku=10;` |
| **A 读到的结果** | **`1`**（ReadView 延迟到 T3 第一条快照读才创建！） | **`2`**（T1 启动事务时立刻创建了 ReadView！） |

> 注意：`SELECT 1` 不访问任何 InnoDB 表，不会触发建立 ReadView。需要严格固定开始时刻的对账导出（比如 `mysqldump --single-transaction`），底层用的就是 `START TRANSACTION WITH CONSISTENT SNAPSHOT`。

顺便看一眼 **RC 级别下的“假缺货/假超卖”报表**：如果 Java 对账服务在 RC 隔离级别下分两次 DAO 查询——第一句先算 `orders` 占用件数（在 B 提交前读到 `4`），第二句再查 `stock.available`（在 B 提交后读到 `1`），Java 把两者拼在一起算 `6 - 4 - 1 = 1`，立刻误报“丢了一把键盘”！如果把两句顺序倒过来，还会算出 `6 - 5 - 2 = -1` 的“假超卖”。两个 DAO 都没读到脏数据，错就错在两次读跨了一次提交。把对账放进**同一个 RR 快照**里（或合并成单条 SQL），就能彻底消除。

如果把隔离级别继续提到 `SERIALIZABLE`，在显式事务里执行普通 `SELECT available FROM stock WHERE sku = 10;`，InnoDB 会自动给它加上共享锁，B 的 `UPDATE stock` 会直接卡住等待 A 提交或回滚——这就是为什么报表对账宁可用 RR 快照读，也不用 `SERIALIZABLE` 去拖垮线上写入。

### 6.5 写偏差（Write Skew）：连 RR 快照也拦不住的跨行 Bug

假设店铺规定：“键盘（10）和鼠标（20）至少有一种处于上架状态（`enabled = 1`）”。A 和 B 两个运营同时在 RR 事务里执行下架检查：

```sql
-- 准备测试表（自动提交）
CREATE TABLE gate_lab (
  sku INT PRIMARY KEY, enabled TINYINT NOT NULL CHECK (enabled IN (0, 1))
) ENGINE=InnoDB;
INSERT INTO gate_lab VALUES (10, 1), (20, 1);
```

| 时刻 | 会话 A（想下架键盘 10） | 会话 B（想下架鼠标 20） |
|---|---|---|
| T1 | `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ; START TRANSACTION;`<br>`SELECT SUM(enabled) FROM gate_lab;` → 读到 `2`（觉得安全） | `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ; START TRANSACTION;`<br>`SELECT SUM(enabled) FROM gate_lab;` → 也读到 `2`（觉得安全） |
| T2 | `UPDATE gate_lab SET enabled = 0 WHERE sku = 10;`（只锁行 10） | `UPDATE gate_lab SET enabled = 0 WHERE sku = 20;`（只锁行 20，**互不阻塞**） |
| T3 | `COMMIT;` | `COMMIT;` |
| T4 | 最终查询 `SELECT SUM(enabled) FROM gate_lab;` → **`0`**！两个商品全被下架了！ | |

A 和 B 修改的是不同的行，没有行锁冲突，也没有丢失更新，但合在一起违反了“至少保留一种上架”的跨行约束——这就是**写偏差（Write Skew）**。

**修复方法**：在事务内让所有参与方按**统一主键顺序**把涉及约束的所有行都用 `FOR UPDATE` 锁住再判断（比如都先锁 `sku=10` 再锁 `sku=20`），或者引入一条共同的父级守卫行（如店铺配置行）做 `FOR UPDATE` 串行化。验证完后记得 `DROP TABLE gate_lab;` 清理。

---

## 7. MVCC 原理

### 7.1 两个事务怎么同时读到 2 和 1

第 6 章里，B 已经把键盘库存从 2 扣成 1 并提交了，但更早开启快照的 A 依然能读到 2。InnoDB 显然不可能在每次 `START TRANSACTION` 时把整库复制一份。它采用的是反向思路：**写操作把旧值变化记进 undo log 串成历史版本链，读操作只记一个极轻量的 ReadView（读视图），读到某一行时按规则决定顺着版本链往回退几步**——这就是 **MVCC（多版本并发控制）**。

InnoDB 聚簇索引的每一行记录里，都有几个对业务隐藏的系统列：
- `DB_TRX_ID`（6 字节）：最近一次插入或修改这行记录的事务 ID。
- `DB_ROLL_PTR`（7 字节）：回滚指针，指向 undo log 里用于还原上一个历史版本的记录。
- `DB_ROW_ID`（6 字节）：隐藏自增行 ID，仅在表既没有主键也没有非空唯一索引时才生成（我们的 `stock` 和 `orders` 都有显式主键，不需要它）。

```mermaid
flowchart LR
    %% narrow: TD
    R[当前聚簇行：available=0] -->|DB_ROLL_PTR| U[undo：撤销第二次扣减]
    U --> B[逻辑重建：available=1]
    B -->|DB_ROLL_PTR| V[undo：撤销第一次扣减]
    V --> C[逻辑重建：available=2]
```

理解版本链要避免两个误区：
1. **undo log 存的是“回滚所需的差量信息”，不是把整行数据完整拷贝一遍**。内存里只有当前最新行，旧版本是读者沿着 `DB_ROLL_PTR` 临时重建出来的。
2. **删除标记（Delete Mark）是逻辑版本的一部分**：删除一行时 InnoDB 先给当前记录打上删除标记（等 Purge 清理）。如果这个删除操作对当前 ReadView 可见，结果就是“行不存在”，**绝不能跳过删除标记继续往回把旧活行捞出来**；只有删除本身对当前 ReadView 不可见时，才继续往回重建删除前的版本。

### 7.2 ReadView 四要素与可见性判断规则

为什么不能只记录一个“当前已提交的最大事务 ID”来判断可见性？
举个反例：事务 `101` 改了鼠标后一直没提交，事务 `102` 改了键盘很快提交了。如果 ReadView 只记“最大已提交 = 102”，就会把还没提交的 `101` 也误放进来；如果只允许读小于 `101` 的版本，又会漏掉已经提交的 `102`。所以 ReadView 必须把**创建瞬间所有尚未提交的活跃读写事务列表**记下来。

对照 MySQL 8.0 源码中的 [ReadView 类](https://dev.mysql.com/doc/dev/mysql-server/8.0.45/classReadView.html)，它包含四个核心字段：

| 源码字段 | 直观含义 |
|---|---|
| `m_creator_trx_id` | 创建该 ReadView 的事务自己的 ID（纯只读事务尚未分配写 ID 时为 0） |
| `m_ids` | 创建瞬间，系统中**活跃（未提交）**的读写事务 ID 集合 |
| `m_up_limit_id`（低水位 `L`） | `m_ids` 中的最小值（若 `m_ids` 为空，则等于 `m_low_limit_id`） |
| `m_low_limit_id`（高水位 `H`） | 创建瞬间，系统**下一个待分配**的事务 ID（注意：不是 `max(m_ids) + 1`！比如 101 活跃、102~150 都已提交，此时 `H = 151`） |

拿到一行记录的 `trx_id` 后，可见性判断只有四步（严格按顺序）：

```text
visible(trx_id, view):
    1. if trx_id == view.m_creator_trx_id:  return TRUE   // 自己改的，永远可见
    2. if trx_id <  view.m_up_limit_id:     return TRUE   // 生成视图前就已提交，可见
    3. if trx_id >= view.m_low_limit_id:    return FALSE  // 生成视图后才开启的新事务，不可见
    4. return (trx_id not in view.m_ids)                  // 落在 [L, H) 区间：不在活跃列表说明已提交，可见；在列表说明当时未提交，不可见
```

如果当前版本不可见，就顺着 `DB_ROLL_PTR` 重建上一个版本再跑一遍 `visible()`，直到找到第一个可见版本（若该版本带删除标记则返回“不存在”），或者走到链尾返回“不存在”。

> **RC 和 RR 的本质区别，一句话就能说透**：
> - **RC**：每次执行普通 `SELECT` 时，都会**重新生成一个新的 ReadView**，所以能立刻看到其他事务刚提交的修改。
> - **RR**：整个事务只在**第一次普通 `SELECT`**（或 `START TRANSACTION WITH CONSISTENT SNAPSHOT`）时生成一个 ReadView，后面所有普通 `SELECT` 都**复用这张冻结的 ReadView**。

<!--lab:my-view-->

### 7.3 手推一条合法版本链

看下面这个时间线（事务 ID 在事务第一次修改数据时才分配）：

| 顺序 | 发生了什么 | 键盘行最新 `DB_TRX_ID` |
|---|---|---:|
| 1 | T0（ID=100）写入 `v1` 并提交 | 100 |
| 2 | T1 先改鼠标拿到 ID=101，暂不提交 | 100 |
| 3 | T2（ID=102）改键盘为 `v2` 并提交 | 102 |
| 4 | T1 此时改键盘为 `v3`，仍未提交 | 101 |
| 5 | T3 先改支架拿到 ID=103，随后首次普通 `SELECT` 键盘 | 101 |

第 5 步 T3 创建 ReadView 时：活跃写事务有 101 和 103，自己 `m_creator_trx_id = 103`，去掉自己后 `m_ids = [101]`，低水位 `L = 101`，高水位 `H = 104`。此时键盘的版本链从新到旧是 **`101 (v3) → 102 (v2) → 100 (v1)`**。

<!--demo:ReadView版本链可视化.html-->

我们顺着版本链帮 T3 走一遍：
1. 先看 `v3`（`trx_id = 101`）：不等于自己（103），不小于 `L`（101），小于 `H`（104），查 `m_ids` 命中 `[101]` → **不可见**，继续往回找。
2. 再看 `v2`（`trx_id = 102`）：落在 `[101, 104)` 区间内，但 **不在 `m_ids` 中**（说明创建视图时 102 已提交） → **可见！直接返回 `v2`**，不再继续查 `v1`。
3. 哪怕接下来 T1 提交了，T4（ID=104）又把键盘改成 `v4` 并提交，只要 T3 还处于原 RR 事务且自己没改键盘，版本链变成 `104 → 101 → 102 → 100`：104 命中 `>= H` 跳过，101 仍在冻结的 `m_ids` 里跳过，T3 依然稳稳返回 `v2`。

下面用一小段 SQL 模拟四条链的可见性判卷（`K` 键盘更新链、`M` 已删除墓碑链、`N` 视图后新插入链、`S` 自己修改链），验证为什么**绝不能在选版本前先过滤掉删除标记**：

```sql
WITH versions AS (
  SELECT 'K' AS item, 1 AS hop, 104 AS writer, 0 AS gone
  UNION ALL SELECT 'K', 2, 101, 0
  UNION ALL SELECT 'K', 3, 102, 0
  UNION ALL SELECT 'K', 4, 100, 0
  UNION ALL SELECT 'M', 1, 102, 1
  UNION ALL SELECT 'M', 2, 100, 0
  UNION ALL SELECT 'N', 1, 104, 0
  UNION ALL SELECT 'S', 1, 103, 0
), tested AS (
  SELECT *, CASE
    WHEN writer = 103 THEN 1
    WHEN writer < 101 THEN 1
    WHEN writer >= 104 THEN 0
    WHEN writer IN (101) THEN 0
    ELSE 1 END AS can_see
  FROM versions
), choices AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY item ORDER BY hop) AS pick
  FROM tested WHERE can_see = 1
)
SELECT item, hop, writer, gone FROM choices WHERE pick = 1 ORDER BY item;
```

对 `M` 而言，第 1 跳 `102` 可见且 `gone = 1`，必须在最外层过滤 `gone = 0`（返回不存在）；如果提前在 `choices` 里加 `AND gone = 0`，第 2 跳的 `100` 就会被错误复活！

### 7.4 双会话实测与二级索引的 MVCC 边界

先在两个会话里实测“同一条版本链上的快照读、当前读和本事务更新”：

```sql
-- 会话 A（RR）
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT available, ver FROM stock WHERE sku = 10; -- 读到 (2, 0)，建立 ReadView

-- 会话 B（自动提交，连续更新两次）
UPDATE stock SET available = available - 1, ver = ver + 1 WHERE sku = 10; -- (1, 1)
UPDATE stock SET available = available - 1, ver = ver + 1 WHERE sku = 10; -- (0, 2)

-- 回到会话 A
SELECT available, ver FROM stock WHERE sku = 10;            -- (2, 0) 快照读
SELECT available, ver FROM stock WHERE sku = 10 FOR UPDATE; -- (0, 2) 当前读（但不替换 ReadView）
SELECT available, ver FROM stock WHERE sku = 10;            -- (2, 0) 原快照仍在
UPDATE stock SET available = available + 1, ver = ver + 1 WHERE sku = 10; -- 在当前 (0,2) 基础上 +1 → (1,3)
SELECT available, ver FROM stock WHERE sku = 10;            -- (1, 3) 自己写的版本可见！
ROLLBACK;

-- 会话 B 复原基线
UPDATE stock SET available = 2, ver = 0 WHERE sku = 10;
```

<!--lab:my-chain-->

**再看一个面试高频进阶问题：二级索引上没有 `DB_TRX_ID` 和 `DB_ROLL_PTR`，覆盖索引怎么判断 MVCC 可见性？**
InnoDB 在每个二级索引页的页头里存了一个 `PAGE_MAX_TRX_ID`（修改过该页的最大事务 ID）：
1. 如果 `PAGE_MAX_TRX_ID < view.m_up_limit_id`（说明整页最近一次修改都发生在当前 ReadView 创建之前），且记录没有删除标记，则该页所有记录对当前事务一定可见，**直接走覆盖索引返回，无需回表**。
2. 一旦 `PAGE_MAX_TRX_ID >= view.m_up_limit_id`（说明这页里可能有较新的修改或删除），InnoDB 就**必须拿着主键回表到聚簇索引**，沿着聚簇索引的 undo 版本链重建出当前视图可见的行，再核对重建后的二级索引列值是否还匹配原查询条件。

这就是为什么第 4 章说 `EXPLAIN` 显示 `Using index` 并不保证在并发写入下绝对零回表。

### 7.5 为什么一条慢报表会拖垮整个写入系统

事务提交后，它的 undo log 并不能立刻全部删掉：
- **insert undo log**：只用于回滚新插入的行；事务一旦提交，谁都不需要靠它重建更早的版本，所以提交后就能很快回收。
- **update undo log**（包含更新和删除标记）：只要系统里还存在一个比它更老的活跃 ReadView，就可能还要顺着它找历史版本，后台 **Purge 线程** 就绝不能清理它！

如果一个报表事务开启 RR 后挂了半小时不提交，期间所有热点行的 update undo log 都会不断堆积：一方面导致 undo 表空间膨胀、磁盘吃紧，另一方面热点行的版本链越来越长，其他正常请求的快照读每次都要顺着几千上万个历史版本往回爬，CPU 和延迟一起飙升。

线上排查长事务与 Purge 积压，常用下面两条命令：

```sql
-- 1. 找运行时间最长的活跃事务（注意：trx_query 为 NULL 只表示当前空闲，不代表事务已提交！）
SELECT trx_mysql_thread_id, trx_started, trx_state,
       trx_rows_locked, trx_rows_modified, trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;

-- 2. 看 History list length 趋势（未清理的 undo 日志链表长度）
SHOW ENGINE INNODB STATUS;
```

工程落地建议：
- 绝不在事务内做耗时的 RPC、文件下载或人工审批等待。
- 批量导出/对账报表若不要求严格单时刻快照，改成按主键分批短事务（每次处理几千行就提交释放 ReadView）；若必须严格同一时刻快照，放到专用的只读从库或延迟从库上执行，避免拖累主库写入。

---

## 8. 锁机制

### 8.1 从行锁到元数据锁：锁的四个层次

普通 `SELECT` 走 MVCC 快照读，不加锁；一旦你想在“查出来并决定修改”之间挡住别人改同一行，就需要**锁定读（当前读）**：
- `SELECT ... FOR SHARE`（旧语法 `LOCK IN SHARE MODE`）：加**共享锁（S 锁）**。大家都能同时持 S 锁，但谁想加排他锁（X 锁）就得等。
- `SELECT ... FOR UPDATE`（以及所有 `UPDATE` / `DELETE`）：加**排他锁（X 锁）**。与 S 锁、X 锁都互斥。
- MySQL 8.0 还支持在锁定读末尾加 `NOWAIT`（拿不到锁立刻报 3572 退出，不干等）或 `SKIP LOCKED`（直接跳过被别人锁住的行，非常适合多消费者抢任务队列，但绝不能用在普通订单详情查询里，否则会把锁住的订单误判成不存在）。

除了行锁，还有两类容易被忽略的锁：
1. **表级意向锁（IS / IX）**：InnoDB 在给某一行加 S/X 锁之前，会自动先给整张表加意向共享锁（IS）或意向排他锁（IX）。IS/IX 之间互相兼容（所以不同事务改不同行互不阻塞），它们的唯一作用是让后续申请**整表锁**的请求一眼就知道表里有没有行锁，不必逐行扫描。
2. **Server 层元数据锁（MDL）**：保护表结构不被并发破坏。所有 DML/查询自动拿 **MDL 读锁**（彼此兼容），`ALTER TABLE` 等 DDL 需要拿 **MDL 写锁**（与读写锁都互斥）。一个忘了提交的慢查询持着 MDL 读锁，就能让 `ALTER TABLE` 卡住，进而堵死后面所有新来的普通 `SELECT`！

### 8.2 行锁到底锁在什么地方：Record、Gap、Next-Key

InnoDB 的行锁**不是锁在表数据行上，而是锁在索引记录上**。看 `stock` 表的主键索引，目前有 `10`、`20`、`30` 三条记录，它们把整个整数数轴切成了 4 个左开右闭区间：

```text
(-∞, 10]       (10, 20]       (20, 30]       (30, +∞)
───────●──────────────●──────────────●───────────────▶
       10             20             30          supremum(伪最大记录)

• Record Lock（记录锁）：只锁单个索引记录，如 [20]
• Gap Lock（间隙锁）：只锁开区间间隙，如 (10, 20)，只拦插入，不同事务的 Gap 锁可以共存！
• Next-Key Lock（临键锁）：Record + 前方 Gap，如 (10, 20]，RR 下默认加锁单位
• Insert Intention Lock（插入意向锁）：插入前声明要往某个间隙写数据，与已有 Gap 锁互斥
```

特别注意两个核心性质：
1. **Gap 锁之间互不冲突**：事务 A 持有 `(10, 20)` 的 Gap 锁，事务 B 照样能拿到 `(10, 20)` 的 Gap 锁——因为 Gap 锁的唯一目的就是“禁止往这个间隙里插新行”，两人都想禁止插入并不矛盾。但一旦谁接下来想往 `(10, 20)` 里 `INSERT`，申请插入意向锁时就会被对方的 Gap 锁拦住！（这就是 8.5 节双间隙锁死锁的根源。）
2. **二级索引加锁会连带聚簇索引**：通过二级索引执行 `FOR UPDATE` 时，不仅会在二级索引上加锁，还会回表在对应的聚簇索引记录上加 X 锁（防止别人直接按主键绕过来修改同一行）。

<!--lab:my-intent-->

### 8.3 RR 下的加锁规则实测（命中、未命中、范围、非唯一索引）

用 `stock(10, 20, 30)` 和一个临时小表，把面试最常考的 4 种加锁场景一次性验证清楚：

**场景 1：唯一索引等值查询——命中记录**
- A 执行 `SELECT sku FROM stock WHERE sku = 20 FOR UPDATE;`
- 因为主键唯一，不会出现第二个 20，Next-Key Lock `(10, 20]` **退化为纯 Record Lock `[20]`**。
- B 插入 `sku = 15`：**立刻成功**，不阻塞！

**场景 2：唯一索引等值查询——未命中记录**
- A 执行 `SELECT sku FROM stock WHERE sku = 15 FOR UPDATE;`（返回空集）
- 15 不存在，Next-Key Lock `(10, 20]` **退化为纯 Gap Lock `(10, 20)`**（不锁 20 本身）。
- B 插入 `sku = 16`（同在 `(10, 20)` 内）：**阻塞等待**！但 B 执行 `UPDATE stock SET available = 3 WHERE sku = 20;` 却能立刻成功。
- 如果把 A 改成 **RC 隔离级别**，普通搜索不加 Gap 锁，B 插入 16 立刻成功。

**场景 3：唯一索引范围查询与非唯一二级索引查询**
- **唯一索引范围**：`SELECT sku FROM stock WHERE sku > 10 AND sku <= 20 FOR UPDATE;` 在 RR 下从大于 10 开始扫，锁住 `(10, 20]`；因为主键唯一且上界 `20` 精确命中，引擎知道后面不可能再有 `<= 20` 的记录，不必继续锁 `(20, 30]`（若上界没命中，如 `sku <= 25`，就会一直扫到第一个不满足条件的 `30`，连 `(20, 30)` 甚至 `(20, 30]` 一起锁住）。
- **非唯一二级索引等值查询**：假设表 `pick_lab(id PK, depot, phase, KEY by_phase(depot, phase, id))` 存有 `(1,1,11), (1,1,13), (1,2,12), (1,2,15), (2,1,14)`。A 在 RR 执行：
  `SELECT id FROM pick_lab FORCE INDEX(by_phase) WHERE depot = 1 AND phase = 1 FOR UPDATE;`
  因为 `by_phase` 不是唯一索引，引擎必须向右一直扫描到**第一个不满足条件的记录 `(1, 2, 12)` 才停**！它会在 `(1,1,11)` 和 `(1,1,13)` 上加 Next-Key Lock 并回表锁主键 11、13，同时在第一个不满足条件的 `(1, 2, 12)` 上加 **Gap Lock**（防止在 `(1,1,13)` 和 `(1,2,12)` 之间插入新的 `(1,1,x)`），但不会锁住更后面的 `(1, 2, 15)`。

**场景 4：无索引 / 走主键全表扫描**
- 如果把上面查询改成 `FORCE INDEX(PRIMARY)` 全表扫描：
  - 在 **RR** 下，InnoDB 会给扫描经过的**所有聚簇索引记录及其间隙都加上 Next-Key Lock**，表现得就像锁了整张表！此时 B 修改完全无关的 `id = 15` 也会被立刻拦住。
  - 在 **RC** 下，MySQL 做了优化：Server 层判断 `id = 15` 不满足 `WHERE` 条件后，会**提前释放**该行上的记录锁，B 修改 15 可以成功。

<!--lab:my-interval-->

### 8.4 锁等待排查与 1205 超时只回滚单句的坑

当会话 B 发生锁等待时，在有权限的观察窗口用 `performance_schema.data_lock_waits` 关联 `data_locks`，一眼就能揪出“谁在等谁、等的是哪棵索引的什么锁”：

```sql
SELECT r.THREAD_ID AS waiting_thread, b.THREAD_ID AS blocking_thread,
       r.OBJECT_NAME, r.INDEX_NAME,
       r.LOCK_MODE AS requested, b.LOCK_MODE AS held, r.LOCK_DATA
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS r
  ON r.ENGINE = w.ENGINE AND r.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS b
  ON b.ENGINE = w.ENGINE AND b.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID
WHERE r.OBJECT_SCHEMA = 'forge_shop';
```

看清两个细节：
1. `LOCK_DATA` 上显示 `20` 且 `LOCK_MODE` 含 `GAP` 时，代表锁的是 `20` **前面**的间隙 `(10, 20)`，因为间隙锁挂在区间右端记录上。
2. **锁等待超时（错误码 1205）的默认行为与 1062 一样危险！** `innodb_rollback_on_timeout` 默认是 **`OFF`**。也就是说，如果 B 在一个事务里先成功更新了第 1 行，再更新第 2 行时等锁超时报 1205，**InnoDB 默认只回滚超时的第 2 条语句，第 1 条语句的修改和它的行锁依然留在事务里**！业务捕获 1205 后，必须显式执行整笔 `ROLLBACK`，再决定是否重试。

### 8.5 制造两种经典死锁（AB-BA 与双间隙锁）

**死锁一：经典 AB-BA 等待环**

| 步骤 | 会话 A | 会话 B |
|---|---|---|
| 1 | `START TRANSACTION;`<br>`SELECT sku FROM stock WHERE sku = 10 FOR UPDATE;`（持 10） | |
| 2 | | `START TRANSACTION;`<br>`SELECT sku FROM stock WHERE sku = 20 FOR UPDATE;`（持 20） |
| 3 | `SELECT sku FROM stock WHERE sku = 20 FOR UPDATE;`（**等 B 放 20**） | |
| 4 | | `SELECT sku FROM stock WHERE sku = 10 FOR UPDATE;`（**闭环！立刻报 1213**） |

```mermaid
flowchart LR
    A[A 持有 sku=10] -->|等待 sku=20| B[B 持有 sku=20]
    B -->|等待 sku=10| A
```

InnoDB 默认开启死锁检测（`innodb_deadlock_detect = ON`），形成环的瞬间会自动挑一个回滚代价较小（undo 量较少）的事务作为受害者，整笔回滚并抛出 **1213 Deadlock**，让另一方顺利继续。执行 `SHOW ENGINE INNODB STATUS;` 查看 `LATEST DETECTED DEADLOCK` 段即可看到双方持锁、等锁和受害者信息。

**死锁二：线上极隐蔽的“双间隙锁 + 插入意向锁”死锁**
很多业务习惯写成“先 `SELECT ... FOR UPDATE` 查记录存不存在，不存在就 `INSERT`”，在 RR 隔离级别下高并发必出死锁！

| 步骤 | 会话 A（RR） | 会话 B（RR） | 锁状态变化 |
|---|---|---|---|
| 1 | `START TRANSACTION;`<br>`SELECT sku FROM stock WHERE sku = 15 FOR UPDATE;` | | 返回空，A 拿到 `(10, 20)` **Gap 锁** |
| 2 | | `START TRANSACTION;`<br>`SELECT sku FROM stock WHERE sku = 15 FOR UPDATE;` | 返回空，Gap 锁兼容，B **也拿到 `(10, 20)` Gap 锁** |
| 3 | `INSERT INTO stock(sku,title,initial_qty,available) VALUES (15,'线材',1,1);` | | A 申请插入意向锁，被 B 的 Gap 锁挡住，**A 阻塞** |
| 4 | | `INSERT INTO stock(sku,title,initial_qty,available) VALUES (16,'转接头',1,1);` | B 申请插入意向锁，被 A 的 Gap 锁挡住，**闭环死锁，报 1213！** |

记住这个结论：**在 RR 下，查询不到记录时的 `FOR UPDATE` 并不能给你“唯一创建权”，反而容易和并发线程互锁间隙引发死锁**。防重创建直接依靠**唯一索引 + 捕获 1062 回滚后回查**最稳妥。

<!--lab:my-cycle-->

### 8.6 防死锁设计、有界重试与 Online DDL 阻塞排查

工程中预防与处理锁冲突，抓住三条铁律：
1. **统一加锁顺序**：购物车一次扣多个 SKU 时，先在 Java 里按 `sku` 升序去重排序，所有事务都按 `10 → 20 → 30` 的顺序加锁，从数学上消灭等待环。
2. **区分四种数据库异常，做有界退避重试**：
   - `1213`（死锁）：服务端已整笔回滚，释放连接后做有界随机退避重试（限制总超时时间和最大次数，别在网关、服务、DAO 三层叠加重试放大 27 倍流量！）。
   - `1205`（锁超时）：默认只撤单句，必须先显式 `ROLLBACK` 确认清理成功，再决定是否重试。
   - `1062`（重复键）：显式 `ROLLBACK`，开新事务按唯一键回查业务结果。
   - 提交时网络断开：不能盲目重发新单，按原 `request_id` 查证。
3. **警惕 Online DDL 与 MDL 排队雪崩**：
   MySQL 8.0 支持 `ALGORITHM=INSTANT`（秒级改元数据加列）、`INPLACE`（原地重建/加索引，配合 `LOCK=NONE` 允许主体阶段并发读写）和 `COPY`（锁表拷贝）。但**哪怕是 `INSTANT` 加列，在开始和结束的瞬间也必须拿到表级排他 MDL 锁**！

```mermaid
sequenceDiagram
    participant A as A 慢报表（持共享 MDL）
    participant B as B ALTER TABLE（等排他 MDL）
    participant C as C 线上订单查询（新申请共享 MDL）
    A->>A: 长事务未提交，一直占着共享 MDL
    B->>B: 申请排他 MDL，被 A 阻塞进入等待队列
    C->>C: 排在 B 的排他请求后面，全部卡死！
```

这就是为什么线上跑一个看似无害的 `ALTER TABLE` 经常把整个核心业务打挂：只要库里恰好有一个没提交的长查询 A，DDL 就会卡在 `Waiting for table metadata lock`，接着把后面所有正常 `SELECT`（C）全部堵在队列里直至连接池打满！上线 DDL 必须：先查 `innodb_trx` 排空长事务，给 DDL 会话设置短的 `SET SESSION lock_wait_timeout = 5;`（拿不到 MDL 锁立刻退出别堵业务），并在低峰期执行。

---

## 9. 日志体系：binlog、redo log、undo log

### 9.1 一笔订单留下的三种日志

每次下单都要同时改库存页、订单聚簇页和多棵二级索引页，这些页在磁盘上东一块西一块。如果每次提交都要把所有脏页同步随机写回磁盘，性能会直接崩掉；而如果不写盘就返回成功，断电就会丢单。MySQL 用三套各司其职的日志解开了这个死结：

| 日志 | 归属层 | 记录内容 | 核心用途 | 何时可清理 |
|---|---|---|---|---|
| **undo log** | InnoDB | 逻辑反向操作（插入的反向是删除，更新记旧值） | 事务回滚、MVCC 历史版本重建 | 事务结束且没有老 ReadView 依赖后由 Purge 清理 |
| **redo log** | InnoDB | 物理页修改（某表空间某页偏移量改了哪些字节） | **崩溃恢复（保证持久性 D）** | 对应脏页刷盘、Checkpoint 推进后循环复用 |
| **binlog** | Server 层 | 逻辑变更事件（ROW/STATEMENT/MIXED）及事务边界 | **主从复制、按时间点恢复（PITR）**、CDC 订阅 | 按过期策略（如 `binlog_expire_logs_seconds`）归档清理 |

注意一个关键点：**undo log 本身也存储在数据页里，对 undo 页的修改同样会记入 redo log**。否则机器断电后，连用来回滚未提交事务的 undo 信息都会丢失。

### 9.2 WAL 与 redo log 环形缓冲

InnoDB 采用 **WAL（Write-Ahead Logging，预写日志）** 策略：修改数据时，先在内存 Buffer Pool 里改数据页并把变更写成顺序追加的 redo log，只要 redo log 落盘，事务就可以安心返回提交成功，脏页留给后台线程慢慢刷回磁盘——把昂贵的**随机写**变成了极快的**顺序写**。

redo log 在磁盘上是一个固定大小的**环形文件组**（MySQL 8.0.30+ 改由 `innodb_redo_log_capacity` 统一管理），由两个指针控制循环写入：

```text
          ┌──────────────────────────────────────────┐
          │    已落盘可覆盖区   │    待刷脏页区      │
          └────────────────────▲────────────────▲────┘
                               │                │
                          checkpoint        write pos
                         (已刷盘推进点)     (当前写入点)
```

- **`write pos`**：当前 redo log 写到的位置，边写边顺时针推进。
- **`checkpoint`**：当前需要擦除的位置，推进 `checkpoint` 之前必须把对应区间的脏页刷回磁盘表空间。
- **`write pos` 与 `checkpoint` 之间的空着的部分**，用于记录新操作。如果写入太猛、`write pos` 追上了 `checkpoint`，说明 redo log 写满了，此时 InnoDB 必须暂停新写入，紧急把一批脏页刷盘以推进 `checkpoint`——线上监控看到写入抖动掉底，经常就是这里卡住了。
- 每个数据页页头都记录了最后修改它的 **LSN（Log Sequence Number，日志序列号）**。崩溃恢复扫描 redo log 时，如果某条 redo 的 LSN 小于等于磁盘数据页上的 LSN，说明这笔修改早已刷盘，**直接跳过**；只有大于数据页 LSN 的 redo 才会重放。

可以用下面命令检查当前刷盘策略和 LSN 进度：

```sql
SELECT @@global.innodb_flush_log_at_trx_commit AS redo_policy,
       @@global.sync_binlog AS binlog_policy,
       @@global.log_bin AS binlog_on,
       @@session.binlog_format AS event_format;
SHOW ENGINE INNODB STATUS; -- 查看 LOG 段里的 Log sequence number / Log flushed up to / Last checkpoint at
```

<!--lab:my-wal-->

### 9.3 页撕裂（Doublewrite）、双 1 策略与组提交

**1. Doublewrite Buffer（双写缓冲）防页撕裂**
InnoDB 一页是 16 KiB，而操作系统和磁盘底层写入通常以 4 KiB 为单位。如果刷脏页写到一半（比如只写了 8 KiB）突然断电，磁盘上就会留下一半旧数据、一半新数据的**撕裂页（Partial Page Write）**。此时 redo log 也没法救，因为物理 redo 依赖一个完好的基准页！
InnoDB 的解法很简单：刷脏页之前，先顺序把完整的 16 KiB 页拷贝一份到磁盘的 **Doublewrite Buffer** 区域落盘，再往正式表空间文件写。恢复时如果发现正式页校验和损坏，就从 Doublewrite Buffer 里拷回完好副本，再重放 redo log。

**2. 双 1 刷盘策略（金融/订单库标准配置）**
- `innodb_flush_log_at_trx_commit`（控制 redo log）：
  - **`1`（默认，最安全）**：每次 `COMMIT` 都把 redo log buffer 写入 OS Cache 并调用 `fsync` 刷到物理磁盘。
  - **`2`**：每次 `COMMIT` 只 `write` 到 OS Cache，后台每秒 `fsync` 一次。MySQL 进程挂了不丢数据，但整机断电/OS 崩溃会丢近期提交。
  - **`0`**：提交时不写也不刷，完全靠后台每秒统一写和刷，MySQL 进程崩了就会丢数据。
- `sync_binlog`（控制 binlog）：
  - **`1`（默认，最安全）**：每次事务提交组都 `fsync` binlog 到磁盘。
  - **`0`**：交给操作系统决定何时刷盘；**`N`**：每累积 N 个提交组刷一次。

**3. 双 1 为什么没有把性能拖死？靠组提交（Group Commit）！**
如果 50 个并发事务同时提交，各自调一次 `fsync`，磁盘根本扛不住。MySQL 在提交阶段把多个并发事务打包成一组，只做**一次磁盘 `fsync`**，拆成三个流水线阶段：
1. **Flush 阶段**：把本组所有事务的 binlog 缓存统一 `write` 到 OS Page Cache（顺便把 redo prepare 刷盘）。
2. **Sync 阶段**：对本组 binlog 执行**一次 `fsync`** 刷入物理磁盘（并发越高，一次 `fsync` 摊薄的事务越多）。
3. **Commit 阶段**：按顺序通知 InnoDB 引擎完成各事务的 commit 标记并释放锁。

### 9.4 内部两阶段提交（2PC）：让 redo log 和 binlog 达成一致

如果先让 InnoDB 彻底提交再写 binlog，中间断电就会出现“主库有这笔订单，但 binlog 里没有，从库永远同步不到”；反过来先写 binlog 再提交 InnoDB，中间断电就会出现“主库没这单，从库却多了一单”。

为了保证两份日志逻辑完全一致，MySQL 在单机内部引入了**两阶段提交（2PC）**：

```mermaid
sequenceDiagram
    participant C as 客户端
    participant S as Server 层
    participant I as InnoDB (redo)
    participant B as binlog
    C->>S: COMMIT
    S->>I: 阶段1 (Prepare)：写 redo log 并标记 PREPARE，刷盘
    I-->>S: Prepare 完成
    S->>B: 写完整 binlog 事务（含 XID），刷盘
    B-->>S: binlog 落盘完成
    S->>I: 阶段2 (Commit)：写 redo log COMMIT 标记
    I-->>S: Commit 完成
    S-->>C: 返回提交成功
```

崩溃重启时的裁决规则极其清晰（**以 binlog 是否完整落盘作为分水岭**）：

| 崩溃瞬间的持久化证据 | 重启恢复的裁决 | 原因 |
|---|---|---|
| redo 还没到 PREPARE | **回滚** | 事务根本未进入提交阶段 |
| redo 已 PREPARE，但 binlog 里没有对应完整 XID 事务 | **回滚** | binlog 没落盘，从库看不到，主库也回滚以保一致 |
| redo 已 PREPARE，且 binlog 里有完整持久的对应 XID 事务 | **提交** | binlog 已落盘可能被从库拉走，主库必须补齐提交 |
| redo 已 COMMIT，但回执在网络里丢了 | **保留提交** | 事实已生效，客户端超时必须靠 `request_id` 查证 |

<!--lab:my-xid-->

### 9.5 崩溃恢复的真实过程与 PITR 误删恢复

> **⚠️ 纠正一个流传极广的八股错误**：很多人说“崩溃恢复时只重放已提交事务的 redo log”，**这是错的！**
> 在真实的 InnoDB 崩溃恢复中，一个数据页上可能同时混合了已提交事务 A 和未提交事务 B 的修改，甚至共同依赖同一次 B+ 树页分裂。因此恢复严格分两步走：
> 1. **Redo 阶段（前滚）**：从最后一个 Checkpoint 开始，**重放所有大于数据页 LSN 的 redo log（包括已提交事务、未提交事务以及 undo 页本身的修改）**，把所有数据页和 undo 页的物理结构还原到宕机那一刻的完整一致状态。
> 2. **Undo 阶段（回滚）**：结合 binlog 裁决所有处于 `PREPARE` 状态的事务（有完整 binlog 的补提交，没有的回滚），然后利用刚刚恢复完整的 **undo log**，把所有未提交事务的修改全部干净回滚！

**纸面验证**：键盘原本剩 2 把。事务甲扣 1 把、插订单 106 并提交；事务乙随后扣 1 把（还没插订单，未提交），此时包含 `available = 0` 的脏页被刷到了磁盘，紧接着断电。重启恢复后键盘剩几把？
答案是 **1 把（且 106 存在）**：Redo 阶段先确保物理页和 undo 页完整，Undo 阶段发现乙未提交，用乙的 undo 把库存从 0 回滚到 1，而甲已提交被保留。

<!--lab:my-replay-->

**如果是操作员误删且已经 `COMMIT` 了怎么办？**
崩溃恢复会忠实地保留已提交的误删！此时必须靠 **全量备份 + binlog 按时间点/位置恢复（PITR）**，在**隔离的新实例**上操作，绝不直接往线上库导：
1. 找误删前最近一次全备（备份时用 `mysqldump --single-transaction --source-data=2`，备份文件头部注释里会精确记下快照对应的 binlog 文件名和起始位置 `P`）。
2. 用 `mysqlbinlog --base64-output=DECODE-ROWS -vv` 解码 binlog，找到误删事务的**起始位置 `Q`**（一定要停在整笔事务的起点之前，不能停在事务中间）。
3. 在隔离实例先导入全备 `base.sql`（还原到位置 `P`），再用 `mysqlbinlog --start-position=P --stop-position=Q` 导出增量并回放，精准还原到误删前一瞬间，核对数据后再制定向线上回补的方案（不能粗暴覆盖误删之后的合法新订单）。

### 9.6 主从复制、并行复制与主从延迟排查

MySQL 主从复制走三段路，涉及三个核心线程：

```mermaid
flowchart LR
    %% narrow: TD
    M[主库提交写 binlog] -->|Dump 线程推送| R[从库 I/O 线程接收]
    R --> RL[写入 Relay Log]
    RL -->|SQL / Coordinator 线程调度| W[Worker 线程并行回放]
    W --> S[从库提交可见]
```

- **binlog 三种格式**：`STATEMENT`（记原始 SQL，日志小但遇到 `NOW()`/`UUID()` 易主从不一致）、**`ROW`（默认推荐，记录每一行变更前后的实际值，主从最一致且方便 CDC 解析）**、`MIXED`（自动切换）。
- **异步 vs 半同步**：默认异步复制主库提交不等从库；半同步复制（Semi-Sync）要求至少一个从库确认**已收到并写入 Relay Log** 才给客户端返回成功（降低主库宕机丢数据风险，但仍不保证从库已经回放完成）。
- **并行复制演进（解决单线程回放追不上主库并发写入）**：
  - **`LOGICAL_CLOCK`（MySQL 5.7+）**：利用主库组提交信息，在 binlog 里记录 `last_committed` 和 `sequence_number`。凡是在主库**同一组提交**（或锁持有期不重叠）的事务，证明它们在主库上本来就没有锁冲突，从库多个 Worker 就可以安全并行回放。
  - **`WRITESET`（MySQL 8.0 默认配合 `LOGICAL_CLOCK`）**：更进一步！主库为每个事务修改的每一行计算主键/唯一键的哈希集合（WriteSet）。只要两个事务改的**不是同一行**（WriteSet 无交集），就算它们在主库上不是同一组提交，从库也能安全并行回放，极大缓解低并发主库下的从库延迟！

排查主从延迟时，在从库执行 `SHOW REPLICA STATUS;`（旧版 `SHOW SLAVE STATUS;`）和 `SELECT * FROM performance_schema.replication_applier_status_by_worker;`：

| 现象 | 瓶颈段 | 典型原因与对策 |
|---|---|---|
| 主库已提交，从库 `Retrieved_Gtid_Set` 没收到 | 传输段 | 网络抖动、I/O 线程中断、主库 binlog 被提前清理 |
| 已收到 Relay Log，但 `Executed_Gtid_Set` 落后越来越多 | 回放段 | 主库跑了大事务（单事务删百万行）、无主键表全表更新、热点行锁冲突、从库磁盘/规格太差 |
| `Seconds_Behind_Source` 显示为 0，业务却查不到刚下的单 | 指标失真或视图问题 | 网络断续时 SQL 线程追平了落后的 I/O 线程也会显示 0！必须对比 GTID 集合；或应用连错了读快照 |

<!--lab:my-lag-->

### 9.7 写后立即读与计划内主从切换

解决“刚下单立刻跳转详情页却因为主从延迟查不到”的三种工程方案：
1. **核心链路强制走主库**：下单后跳转订单详情、支付结果页等强一致路径直接路由主库，别依赖“写后 2 秒读主”这种脆弱的经验值。
2. **GTID 精确等待**：主库提交后把该事务的 GTID 传给下游，从库查询前执行 `SELECT WAIT_FOR_EXECUTED_GTID_SET(@gtid, 1);`（返回 0 表示已追平，返回 1 表示超时则降级读主库），**等完之后再开新事务读**（如果先开 RR 快照再等，旧快照依然看不见！）。
3. **前端直接透传**：下单接口已返回完整订单号与状态，详情页首屏直接展示或合并接口。

**计划内主从切换（主库 P 切到从库 R）必须守住三条检查**：
1. **先停写再取交接点**：先切断业务写入口并给旧主开启 `super_read_only = ON`（挡住后台定时任务和连接池旧连接），排空在途事务后再读取 P 的最终 `@@global.gtid_executed` 记为 `@goal`。
2. **用集合差验全量一致**：在 R 上等 `@goal` 执行完后，同时检查 `GTID_SUBSET(@goal, @@global.gtid_executed) = 1`（确认没缺任何事务）和 `GTID_SUBTRACT(@@global.gtid_executed, @goal) = ''`（确认 R 上没有多出不明来源的脏写入）。
3. **切流量并验探针**：切换后写入一条探针记录并核对 `@@global.server_uuid`，确认新写全落到 R、旧主 P 彻底拒绝写入。

---

## 10. SQL 优化

### 10.1 优化的第一步：先找最耗资源的 SQL

优化不是凭感觉给表乱加索引，而是先按真实负载排优先级。在 MySQL 8.0 里，直接查 `performance_schema.events_statements_summary_by_digest`（把结构相同、参数不同的 SQL 聚合成一条摘要）：

```sql
SELECT DIGEST_TEXT, COUNT_STAR,
       ROUND(SUM_TIMER_WAIT / 1000000000000, 3) AS total_s,
       ROUND(AVG_TIMER_WAIT / 1000000000, 3) AS avg_ms,
       SUM_ROWS_EXAMINED, SUM_ROWS_SENT,
       SUM_CREATED_TMP_DISK_TABLES
FROM performance_schema.events_statements_summary_by_digest
WHERE SCHEMA_NAME = 'forge_shop'
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 10;
```

看排行时兼顾两个维度：
- **压降数据库总 CPU 负载**：优先治 `total_s` 最高的（比如一条 SQL 平均只跑 2 ms，但一分钟跑 10 万次，累计吃掉 200 秒数据库时间）。
- **保核心接口尾延迟**：优先治 `avg_ms` 极高或频繁超时的核心链路（如支付回调、下单扣库存）。
- 注意看 `SUM_ROWS_EXAMINED` 和 `SUM_ROWS_SENT` 的比值：如果扫描 10 万行只返回 20 行，大概率是索引没选对或深分页扫废了大量数据。

<!--lab:my-slow-->

### 10.2 造一张 10,000 行的偏斜样本表

原始 `orders` 只有 5 行，优化器看一眼可能直接全表扫描，没法真实观察索引代价。在当前连接建一张可随连接关闭自动销毁的临时表 `feed_test`（10,000 行），刻意造出真实业务里常见的数据偏斜和列相关性：
- 用户 `7` 是超级大客户，占了 **8,000 行**，但只有 **1%（80 行）** 是 `NEW`；
- 用户 `8` 有 20 行，**100% 全是 `NEW`**；
- 用户 `9` 有 20 行，**0% 是 `NEW`**（全是 `PAID`）。

```sql
CREATE TEMPORARY TABLE feed_test (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  created_at DATETIME NOT NULL,
  status VARCHAR(12) NOT NULL,
  price_cent INT NOT NULL,
  note VARCHAR(200) NOT NULL,
  KEY ix_time(user_id, created_at, id, status)
) ENGINE=InnoDB;

INSERT INTO feed_test(id, user_id, created_at, status, price_cent, note)
WITH digits AS (
  SELECT 0 AS d UNION ALL SELECT 1 UNION ALL SELECT 2
  UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5
  UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9
), seq AS (
  SELECT a.d + 10*b.d + 100*c.d + 1000*e.d AS n
  FROM digits a CROSS JOIN digits b CROSS JOIN digits c CROSS JOIN digits e
)
SELECT n + 1,
       IF(n < 8000, 7, 8 + MOD(n, 100)),
       DATE_ADD('2026-05-01 00:00:00', INTERVAL n SECOND),
       IF(MOD(n, 100) = 0, 'NEW', 'PAID'),
       1000 + MOD(n, 50),
       REPEAT('x', 120)
FROM seq;
```

### 10.3 看懂 `EXPLAIN`、`key_len` 计算与 `EXPLAIN ANALYZE`

对用户 7 的待支付订单列表分别跑传统 `EXPLAIN`（只估算，不真跑）和 `EXPLAIN ANALYZE`（MySQL 8.0.18+，**会真正执行 SQL** 并打印每个执行算子的真实耗时与行数，线上大查询慎用！）：

```sql
EXPLAIN FORMAT=TRADITIONAL
SELECT id, created_at, price_cent FROM feed_test
WHERE user_id = 7 AND status = 'NEW'
ORDER BY created_at DESC, id DESC LIMIT 20;

EXPLAIN ANALYZE
SELECT id, created_at, price_cent FROM feed_test
WHERE user_id = 7 AND status = 'NEW'
ORDER BY created_at DESC, id DESC LIMIT 20;
```

**1. 读懂 `EXPLAIN` 的核心字段**

| 字段 | 怎么看 | 容易误判的地方 |
|---|---|---|
| `type` | 访问效率从好到坏：`system` > `const`（主键/唯一等值）> `eq_ref`（JOIN 时被驱动表走主键/唯一）> `ref`（非唯一等值）> `range`（索引范围）> `index`（扫整棵索引树）> `ALL`（全表扫描） | 看到 `index` 别高兴，它和 `ALL` 一样是从头扫到尾，只是扫的二级索引比聚簇表窄一点 |
| `key` / `key_len` | 实际选中的索引，以及用到了联合索引的前几个字节 | 靠 `key_len` 精准判断联合索引到底用到了第几列！ |
| `rows` / `filtered` | 预计扫描行数 / 经 `WHERE` 过滤后预计剩余的百分比 | 都是基于统计信息的估算值，并非实际扫描行数 |
| `Extra` | `Using index`（覆盖索引）、`Using index condition`（ICP）、`Using where`（Server 层过滤）、`Using filesort`（额外排序）、`Using temporary`（临时表） | `Using filesort` 不一定写磁盘，内存够就在 `sort_buffer` 里排完 |

**2. 手算 `key_len`（面试必考！）**
`key_len` 告诉你联合索引到底命用了前几列，计算规则只有 4 条：
- 定长整数：`INT` = 4 字节，`BIGINT` = 8 字节，`DATETIME`（无小数秒）= 5 字节，`DATETIME(6)` = 8 字节。
- 字符串：`VARCHAR(N)` 按字符集最大字节数算（`utf8mb4` 每字符 4 字节，`ascii` 每字符 1 字节），**额外 +2 字节**存实际长度（变长开销）。
- 可空列：允许 `NULL` 的列**额外 +1 字节**存 NULL 标志位，`NOT NULL` 不加。
- 举例验证：在 `orders` 表的 `ix_feed(user_id, created_at, id, status)` 上（全为 `NOT NULL`）：
  - 只用到 `user_id`（`BIGINT NOT NULL`）：`key_len = 8`。
  - 用到 `user_id + created_at`（`DATETIME(6) NOT NULL`）：`key_len = 8 + 8 = 16`。
  - 若 `status` 为 `VARCHAR(12) utf8mb4 NULL`，再把 `status` 用上：`key_len` 还要加上 `12 × 4 + 2 + 1 = 51` 字节！

**3. 读懂 `EXPLAIN ANALYZE` 树形输出**
典型输出长这样（从最深缩进的叶子节点往上看数据怎么流向根节点）：

```text
-> Limit: 20 row(s)  (cost=401.20 rows=20) (actual time=0.142..3.815 rows=20 loops=1)
    -> Filter: (feed_test.`status` = 'NEW')  (cost=401.20 rows=80) (actual time=0.139..3.802 rows=20 loops=1)
        -> Index lookup on feed_test using ix_time (user_id=7) (reverse)
           (cost=401.20 rows=4000) (actual time=0.128..3.450 rows=2000 loops=1)
```

读法记住三个要点：
- `actual time=0.128..3.450`：两个数字分别是**吐出第 1 行的平均耗时（ms）**和**吐出所有行的平均耗时（ms）**。
- **父节点的 `actual time` 已经包含了子节点的时间**，千万别把每层耗时相加！
- `rows` 和 `loops` 要乘着看：上面最底层 `Index lookup` 反向扫了 `rows=2000` 条记录（凑够 20 条 `NEW` 就被顶层 `Limit` 喊停了）；如果是嵌套循环 JOIN 的内层，`loops=1500, rows=2` 代表内层累计吐出了 `1500 × 2 = 3000` 行！

<!--lab:my-explain-->

### 10.4 索引重构、统计偏差与直方图

上面用户 7 查 20 条 `NEW` 订单，沿 `ix_time(user_id, created_at, id, status)` 倒扫，由于每 100 条才出现 1 条 `NEW`，引擎被迫扫过 **2,000 条**才凑齐 20 条。现在给 `feed_test` 加一棵把等值列 `status` 提前的联合索引：

```sql
ALTER TABLE feed_test ADD INDEX ix_state(user_id, status, created_at, id);

EXPLAIN ANALYZE
SELECT id, created_at, price_cent FROM feed_test FORCE INDEX(ix_state)
WHERE user_id = 7 AND status = 'NEW'
ORDER BY created_at DESC, id DESC LIMIT 20;
```

这次直接精准定位到 `(7, 'NEW')` 分段的尾部，**只扫 20 条就停**，候选条目从 2,000 降到 20！
但工程上别急着删掉旧索引 `ix_time`：如果还有一个“查看用户全部状态订单（不传 `status`）”的接口，新索引 `ix_state` 把数据先按 `status` 拆成了几段，没法按 `created_at` 全局倒序，必须走额外排序。**索引设计永远是接口组合的权衡**，要看两个接口的 QPS 占比和写放大成本。

**为什么优化器有时会算错行数？**
回到我们的偏斜表：全表 `NEW` 占比是 1%。如果优化器用“列独立性假设”估算用户 8（20 行）和用户 9（20 行）的 `NEW` 数量，都会估成 `20 × 1% = 0.2` 行；可实际上用户 8 有 **20 行**（差 100 倍！），用户 9 有 **0 行**。
MySQL 8.0 引入了**列直方图（Histogram）**（`ANALYZE TABLE t UPDATE HISTOGRAM ON status WITH 8 BUCKETS;`），可以帮优化器掌握**非索引列的单列数据分布**，但单列直方图依然无法刻画“用户 8 全是 NEW”这种**多列相关性**；而且直方图不会随 `INSERT/UPDATE` 自动更新，数据分布漂移后需要定期重新采样。真正要让优化器精准感知多列组合的真实行数，还是靠联合索引的索引探测（Index Dive）。

### 10.5 JOIN 优化（INLJ vs Hash Join）与 `filesort` 排序内幕

**1. JOIN 的驱动表选择与两种算法**
两表 `INNER JOIN` 时，优化器通常选**过滤后结果集更小**的那张表做**驱动表（外表）**，另一张做**被驱动表（内表）**。记住口诀：**小表驱动大表，且被驱动表的连接列必须有索引**。
- **INLJ（Index Nested-Loop Join，索引嵌套循环连接）**：驱动表每吐出 1 行，就拿着连接键去被驱动表的索引树查一次。驱动表有 `N` 行、被驱动表有 `M` 行时，复杂度约 $O(N \log M)$。`EXPLAIN ANALYZE` 里看内表的 `loops` 就是 `N`，如果 `N` 很大（比如 3000），哪怕每次只查 40 行，累计也要扫描 12 万行！
- **Hash Join（MySQL 8.0.18+ 替代老旧的 Block Nested-Loop Join）**：当被驱动表的连接列**没有索引**且是等值连接时，MySQL 8.0 不再做低效的嵌套块扫描，而是把较小表的连接键放进内存建一张 **Hash Table**（受 `join_buffer_size` 限制，放不下则分桶落盘），再顺序扫一遍大表逐行探查哈希表，复杂度降到近似 $O(N + M)$。
- **警惕 Java 里的 N+1 查询**：先查 20 张订单，再在 `for` 循环里调 20 次 `SELECT * FROM stock WHERE sku = ?`，白白产生 21 次网络往返。要么直接 SQL `JOIN`，要么把 20 个 `sku` 去重后用一次 `WHERE sku IN (...)` 批量捞回来在内存拼装。

**2. `Using filesort` 内部是怎么排的（单路 vs 双路）**
当查询无法直接利用索引顺序时，MySQL 会把待排数据放进线程私有的 **`sort_buffer`**（大小由 `sort_buffer_size` 控制）里排序：
- **单路排序（全字段排序）**：把 `SELECT` 需要返回的所有列连同排序键一起塞进 `sort_buffer`，排完直接返回，**不用回表**。但前提是单行总长度不超过 `max_length_for_sort_data`（默认 4096 字节），否则太宽会迅速撑爆 `sort_buffer`。
- **双路排序（rowid 排序）**：当单行太宽超过 `max_length_for_sort_data` 时，只把**排序列 + 主键 ID** 放进 `sort_buffer` 排好序，再拿着排好序的主键回聚簇索引捞一次完整行。
- **内存排序 vs 磁盘归并**：如果待排序总数据量超过了 `sort_buffer_size`，InnoDB 只能把数据拆成多个临时文件落盘，做外部归并排序（`SHOW STATUS LIKE 'Sort_merge_passes'` 会增加），性能断崖式下跌。优化方向：避免 `SELECT *` 减少行宽、用覆盖索引消除排序、必要时适当调大 `sort_buffer_size`。

### 10.6 深分页优化：延迟关联与游标分页

当大客户翻到第 300 页时：

```sql
SELECT id, created_at, note FROM feed_test
WHERE user_id = 7
ORDER BY created_at DESC, id DESC LIMIT 6000, 20;
```

即使走了 `ix_time` 索引，MySQL 也得先顺着索引查出 **6,020 条**记录，对其中每一条都**回表**读出宽字段 `note`，最后把前 6,000 条全部扔掉，只给你最后 20 条！偏移量越深，白做的回表越多。

**方案一：延迟关联（Deferred Join）**
先在窄的覆盖索引里把目标 20 条的主键 `id` 筛出来（前 6,000 条零回表），最后只拿这 20 个 `id` 回表 `JOIN` 取宽列：

```sql
SELECT o.id, o.created_at, o.price_cent, o.qty
FROM (
  SELECT id, created_at FROM orders
  WHERE user_id = 7 ORDER BY created_at DESC, id DESC LIMIT 2, 2
) AS page_ids
JOIN orders o ON o.id = page_ids.id
ORDER BY page_ids.created_at DESC, page_ids.id DESC;
```

（注意外层仍要写 `ORDER BY`，`JOIN` 不保证继承子查询的顺序。）延迟关联消除了前 6,000 次回表，但索引层跳过 6,000 个条目的开销仍在。

<!--lab:my-paging-->

**方案二：游标分页（Keyset / Seek Pagination，最彻底）**
放弃 `LIMIT offset, size`，让前端把**上一页最后一条记录的排序键（`created_at` + 唯一决胜键 `id`）**传回来，直接用 `WHERE` 定位到下一页起点：

```sql
-- 假设上一页最后一条是 105（2026-05-03 08:00:00）
SELECT id, created_at FROM orders
WHERE user_id = 7 AND (
  created_at < '2026-05-03 08:00:00'
  OR (created_at = '2026-05-03 08:00:00' AND id < 105)
)
ORDER BY created_at DESC, id DESC LIMIT 2;
```

游标分页无论翻到第几万页，都直接二分定位到起点只扫 20 行，性能 $O(\log N)$ 恒定；而且完美避免“看第一页时新插入了订单，导致第二页出现重复数据”的错位问题。唯一限制是不支持直接跳到“第 500 页”，非常契合 App 信息流、订单列表和后台导出。

<!--lab:my-cursor-->

### 10.7 `COUNT(*)` / `COUNT(1)` / `COUNT(col)` 与“下一页”技巧

```sql
SELECT COUNT(*), COUNT(1), COUNT(paid_at), COUNT(DISTINCT user_id) FROM orders;
-- 结果：5, 5, 2, 2
```

- **`COUNT(*)` 与 `COUNT(1)` 性能几乎完全一致**：MySQL 官方对 `COUNT(*)` 做了专门优化，不会把整行字段取出来，而是直接挑选最窄的二级索引统计行数；`COUNT(1)` 也是每行放一个非空常量计数，两者同级。
- **`COUNT(列名)` 语义不同且更慢**：它会跳过该列为 `NULL` 的行，且执行器必须真正取出该列的值做非空判断。
- **工程小技巧**：如果列表页只需要展示“有没有下一页”，千万别单独跑一条全表 `COUNT(*)` 去算总页数！直接查 **`LIMIT 21`**（多取 1 条）：如果返回了 21 条，说明有下一页，前端只展示前 20 条，**把第 20 条（不是第 21 条！）作为下一页游标**。实验完别忘了 `DROP TEMPORARY TABLE feed_test;` 清理。

---

## 11. 分库分表

### 11.1 先算账再决定：千万别一到两千万行就盲目分库

第 4 章已经算过，3 层 B+ 树就能装下两三千万行订单。如果只是数据量增长，先按优先级排查更便宜的解法：

1. **冷热分离与归档**：把一年前已完结的历史订单迁到归档库或列存库，在线热表永远保持在千万级以内。
2. **读写分离 + 索引优化**：主库写压力不大、只是列表查询把 CPU 打满时，加合适索引并把非强一致读分流到只读从库。
3. **垂直拆表**：把很少读取的大字段（发票信息、商品快照 JSON、长备注）拆到以 `order_id` 为主键的扩展表，让主表每页能装下更多行，大幅提升 Buffer Pool 命中率。
4. **单行热点问题靠分库分表解决不了**：哪怕只有 100 个 SKU，10 万人同时抢最后 2 把键盘，依然是单行排他锁串行排队，需要靠限流、Redis 预扣或库存分桶（把 1 行库存拆成 10 行子库存），而不是把表水平拆成 16 张。
5. **警惕 MySQL 分区表（Partitioning）的限制**：分区表仍在同一台 MySQL 实例上，分担不了单机写入瓶颈，且 MySQL 8.0 要求**所有主键和唯一索引都必须包含分区键**，并且 InnoDB 分区表**不支持外键**。我们的 `orders` 表有 `uq_request(user_id, request_id)`，无法直接按 `created_at` 做时间分区。

只有当**单机写入吞吐、单表存储容量或备份恢复时间**真正逼近物理上限时，才引入水平分库分表。

### 11.2 拆分后的第一课：画清失效的事务边界

水平分片（按用户把订单拆到多个物理库）+ 垂直分库（订单库与库存库分离）之后，单机时代理所当然的保障全部消失：

```mermaid
flowchart TD
    C[下单请求] --> R[路由层]
    R --> A[订单分片 0]
    R --> B[订单分片 1]
    A --> E[本地消息表 / MQ]
    B --> E
    E --> S[独立库存库]
    S --> O[扣减结果事件]
    O --> R2[回写对应订单分片]
```

两个物理库各有独立的 redo/undo 日志，**单机事务无法跨库回滚，外键约束也无法跨库生效**。一旦决定分库，必须同步重新设计：路由策略、全局 ID、跨片分页聚合、分布式最终一致性以及扩容迁移方案。

### 11.3 分片键选择与“基因法”双维度路由

分片键选不好，分库分表就是灾难。拿 `orders` 表对比三种分片键（假设分 2 片）：
- **按 `user_id` 分片（电商订单最常用）**：同一用户的所有订单都落在同一分片，**“我的订单列表”单分片直达**，且 `UNIQUE(user_id, request_id)` 在单分片内依然完全有效！缺点是客服或物流只拿着 `order_id` 来查时，不知道该去哪个分片，被迫全分片广播查询。
- **按 `order_id` 分片**：查单笔订单直达，但用户查自己订单列表要广播全部分片，且同用户重试如果先生成了新订单号，还会落到不同分片破坏幂等唯一键。
- **按 `sku` 分片**：大促爆款 SKU 流量全砸在一个分片上，立刻产生严重数据倾斜与热点。

**怎么同时满足“按 `user_id` 不广播”和“按 `order_id` 也不广播”？——基因法（Gene Method）！**
核心思想极其巧妙：**生成 `order_id` 时，把 `user_id` 的分片路由位（基因）直接嵌进 `order_id` 的低几位**。

假设系统规划分 **16 个分片**（`2^4 = 16`，需要 4 个比特位保存分片基因 `gene = user_id & 15`，即 `user_id % 16`）：
1. 生成订单号时，先用 Snowflake 或发号器产生高 59 位，再把 `gene`（4 bit）拼到 `order_id` 的最低 4 位：
   $$\text{order\_id} = (\text{base\_id} \ll 4) \mid (\text{user\_id} \ \& \ 15)$$
2. 路由规则统一为**取低 4 位**（`& 15`）：
   - 按 `user_id` 查订单列表：路由到 `user_id & 15`。
   - 按 `order_id` 查订单详情：路由到 `order_id & 15`——因为低 4 位就是原 `user_id` 的基因，**算出的是同一个分片，零广播、零额外映射表！**

用 SQL 立刻验证一下位运算：

```sql
SET @uid = 7, @base_id = 100001;
SET @gene = @uid & 15;                     -- 7 % 16 = 7 (二进制 0111)
SET @order_id = (@base_id << 4) | @gene;   -- 把基因 0111 嵌进 order_id 低 4 位
SELECT @order_id AS order_id,
       (@uid & 15) AS route_by_user,       -- 7
       (@order_id & 15) AS route_by_order; -- 7（完全一致！）
```

> 注意：如果未来要扩容到 32 或 64 个分片，一开始就可以多预留基因位（比如直接预留 10 位支持 1024 个逻辑桶），配合“逻辑桶 → 物理库”的路由映射表，扩容时只需搬迁部分逻辑桶，不需要改历史 `order_id`。

<!--lab:my-route-->

### 11.4 全局分布式 ID：Snowflake 位结构与时钟回拨处理

分库后不能再靠单表 `AUTO_INCREMENT`（多库会撞号）。常见四种方案对比：

| 方案 | 优点 | 缺点与注意点 |
|---|---|---|
| 数据库号段模式（如美团 Leaf-Segment） | 一次批取 1000 个号在内存发，性能高、趋势递增、不依赖时钟 | 节点重启会浪费未用完的余号；号段表本身要高可用 |
| **Snowflake（雪花算法）** | 纯内存本地生成、无中心瓶颈、64 位 `BIGINT` 趋势递增（B+ 树友好） | **强依赖机器时钟**，需分配唯一 `worker_id` |
| 随机 UUID | 零协调、绝对唯一 | 36 字节太宽、完全无序导致 B+ 树频繁页分裂 |

标准 64 位有符号 `BIGINT` 的 Snowflake 布局：
`1 位符号位(固定 0) + 41 位毫秒时间戳差(可用约 69.7 年) + 10 位机器/节点号(最多 1024 节点) + 12 位毫秒内自增序列(每节点每毫秒 4096 个 ID)`。

```sql
SET @delta_ms = 12345, @worker = 17, @seq = 9;
SET @oid = (@delta_ms << 22) | (@worker << 12) | @seq;
SELECT @oid,
       (@oid >> 22) AS elapsed_ms,
       (@oid >> 12) & 1023 AS worker_no,
       (@oid & 4095) AS seq_no; -- 还原出 12345, 17, 9
```

**面试必追问：Snowflake 遇到服务器时钟回拨（NTP 校时把时间往回调了）怎么办？**
- **小幅回拨（如 < 5~50 ms）**：自旋或短暂 `sleep` 等待时钟追上上次记录的最大时间戳 `lastTimestamp`，再继续发号。
- **大幅回拨（如几秒甚至几分钟）**：绝不能继续用旧时间戳发号（会撞号！）。工程常见做法：
  1. 立刻报警并将当前节点从注册中心临时摘除（拒绝发号，由其他健康节点顶上）；
  2. 或者从 10 位 `worker_id` 里划出 2~3 位作为**时钟回拨扩展位（epoch）**，每发生一次回拨就递增扩展位并持久化，保证新发出的 ID 绝不与历史重叠。

<!--lab:my-id-->

### 11.5 跨库分页归并代价与跨片聚合陷阱

如果运营要查**全平台所有用户**最新订单，且按 `user_id` 分了 $S$ 个片，就必须向每个分片发查询再在内存归并。

**1. 跨片 `LIMIT offset, size` 的归并放大数学推导**
假设系统有 $S = 16$ 个分片，运营翻到深分页 `LIMIT 100000, 20`（`offset = 100000, size = 20`）。
因为你不知道全局前 `100020` 条里各分片分别占了多少条（极端情况下可能全在某一个分片里），所以必须向**每一个分片**都请求 `ORDER BY created_at DESC, id DESC LIMIT 0, 100020`！
- 单次跨片拉取候选总量高达：
  $$S \times (\text{offset} + \text{size}) = 16 \times 100020 = 1,600,320 \text{ 条！}$$
- 聚合节点要把这 160 万条全读进内存做 16 路归并排序，最后扔掉前 10 万条只返回 20 条——分分钟 OOM！

**工程解法**：
- **游标下推（Keyset Pushdown）**：把上一页全局最后一条记录的 `(created_at, id)` 下推给每个分片的 `WHERE` 条件，每个分片只需各自取前 `20` 条，总拉取量立刻从 **160 万条** 暴跌到 **$16 \times 20 = 320$ 条**，再用小顶堆/优先队列做多路归并即可！
- **运营后台直接走独立查询库（ES / ClickHouse / 宽表）**：通过 binlog/Canal 异步把各分片订单同步到专门的查询引擎，彻底把重型跨片筛选和任意跳页从交易分片库剥离出去。

**2. 跨片聚合陷阱**
- **`SUM` / `COUNT` / `MAX` / `MIN`** 可以直接对各分片局部结果做二次聚合。
- **`AVG` 绝不能直接把各分片的平均值再求平均！** 比如分片 0 有 1 单（37800 分），分片 1 有 3 单（合计 49600 分），全局均价是 `(37800 + 49600) / (1 + 3) = 21850` 分；直接平均两片均值会算出 `(37800 + 16533.3) / 2 = 27166.7` 分，严重失真。必须改写成各片返回 `SUM` 和 `COUNT`，汇总后再相除。

<!--lab:my-merge-->

### 11.6 拆库后的分布式事务：本地消息表（Outbox）与幂等收敛

订单库和库存库分开后，本地 ACID 没了。高并发电商通常不用性能极差的 2PC/XA 强一致分布式事务，而是把订单状态机扩展出 `PENDING`（占库存中）和 `REJECTED`（占库存失败），采用 **本地消息表 + MQ + 消费端幂等去重** 实现最终一致：

1. **订单分片本地事务**：写入 `PENDING` 订单（带 `UNIQUE(user_id, request_id)`）和一条 `待发送预留事件` 到同库消息表，两步同事务原子提交。
2. **可靠投递**：后台扫表（或订阅 binlog）把事件发往 MQ，发完标记已发送；崩溃重启重发也没关系。
3. **库存库幂等消费**：库存库建一张以 `order_id` 为唯一键的处理流水表。收到消息后在本地事务里先查流水（防重），再执行条件扣减 `available >= qty`，把扣减结果（成功或库存不足，**失败裁决也必须落库记录**，防止补货后消息重放变成错误扣减）与结果事件同事务提交，发回订单分片推进状态为 `NEW` 或 `REJECTED`。
4. **乱序防护（取消先到、预留后到）**：如果用户在预留消息到达前就点了取消，库存库收到取消时先插一条“已取消终态”占位记录，后续迟到的预留消息看到终态直接拒绝，彻底堵住幽灵扣库存。

### 11.7 平滑扩容、迁移竞态与旧进程延迟写栅栏

如果一开始写死了 `user_id % 2`，扩容到 3 台变成 `user_id % 3` 时几乎全量数据都要大搬家。标准做法是**先映射到固定逻辑桶（如 1024 桶），再维护“逻辑桶 → 物理库”的版本化路由表**，扩容时只需把部分桶从旧库迁到新库。

不停机迁移通常采用 **“全量回填 + binlog 增量追平 + 双向对账 + 短暂停写切流”**，但实战中有 **三个极其隐蔽的致命坑**：

**坑一：全量回填覆盖新数据 & 复活已删除行**
如果在全量回填还没彻底结束时就同时在回放 binlog 增量，一条迟到的旧快照回填 `UPDATE` 可能把新库里已经付款的订单 `102` 覆盖回 `NEW`；更狠的是，一条在增量里已经被物理 `DELETE` 的记录 `104`，由于行都不存在了，单靠行内版本号拦不住迟到的回填 `INSERT`，会直接把删掉的行**复活**！
- **解法**：要么严格等全量快照（记录快照对应的 binlog 位点）全部回填完毕且确认无在途回填任务后，再按顺序重放增量；若必须并行，目标库对回填写入使用 `INSERT IGNORE`（绝不覆盖已有行），并对删除记录保留带版本号的墓碑表直至回填彻底结束。

**坑二：只核对行数和总金额，漏掉“张冠李戴”**
如果旧库删了 104（19900 分）又插了 304（19900 分），新库里还是 104，两边行数、件数、总金额全都一模一样！对账必须**按主键升序流式逐行比对所有关键列**，而且对可空列（如 `paid_at`）必须使用 MySQL 的 **NULL 安全等号 `<=>`**（普通 `=` 比较两个 `NULL` 得 `UNKNOWN`，取反 `NOT (UNKNOWN)` 还是 `UNKNOWN`，会被 `WHERE` 漏掉差异！）：

```sql
-- 逐键双向对账核心逻辑（a 为旧库，b 为新库）
WHERE b.id IS NULL OR NOT (
  a.uid = b.uid AND HEX(a.req) = HEX(b.req) AND a.sku = b.sku
  AND a.qty = b.qty AND a.cents = b.cents AND a.st = b.st
  AND (a.paid <=> b.paid) AND a.rev = b.rev
)
```

**坑三：旧进程“睡醒”后继续往旧库写（脑裂写入）**
就算配置中心已经把桶 7 切到了新库（版本 13），某个发生 GC 停顿或网络卡顿的旧 Java 进程，在停顿前读到的还是旧路由（版本 12），醒来后一脚把新订单写进了旧库！

**解法：在旧库本地用“租约/栅栏表（epoch）+ `FOR SHARE` 锁”做写屏障**：

```sql
-- 业务写路径（持有版本 12）：先对桶 7 的守卫行加共享锁（业务写之间互不阻塞）
START TRANSACTION;
SELECT epoch, writable INTO @cur_epoch, @can_write
FROM owner_lab WHERE bucket_id = 7 FOR SHARE;
-- 仅当 @cur_epoch = 12 AND @can_write = 1 才继续写入业务表，否则直接拒绝！

-- 切换控制面：用排他 UPDATE 等所有在途旧写提交完毕，一次性把 writable 置 0、epoch 升为 13
START TRANSACTION;
UPDATE owner_lab SET writable = 0, epoch = 13 WHERE bucket_id = 7 AND epoch = 12;
COMMIT;
```

```mermaid
flowchart TD
    A[旧库允许 epoch=12 写入] --> B[切换线程 UPDATE 守卫行，等在途旧写结束]
    B --> C[旧库 writable=0 彻底拒写，记录最终 binlog 位点]
    C --> D[新库追平增量并逐键对账]
    D -->|有差异| E[保持拒写并修复差异]
    E --> D
    D -->|一致| F[开放新库 epoch=13 写入并发布路由]
```

切流前还要算一笔停写窗口账：假设还差 12 万条增量，新库每秒回放 3000 条、旧库每秒产生 2400 条，净追赶速度 600 条/秒。如果业务只允许停写 10 秒（其中排空、对账、发布占 6 秒，留给纯回放的只有 4 秒，即最多积压 `4 × 3000 = 12,000` 条），就必须先在线继续追 `(120,000 - 12,000) / 600 = 180` 秒，等积压降到 12,000 条以内再执行停写切流。

---

## 12. 高频自测题与参考资料

### 12.1 闭卷复盘：开篇超时事故的全链路证据

回到全书开头周五晚上的事故：用户 7 买 2 把键盘，请求号 `e`，订单号 `106`。页面先超时、订单列表为空，仓库却打出了发货单。已知按时间发生的 5 个事实：
1. 主库条件扣减命中 1 行，订单 106 插入成功。
2. InnoDB 完成 `PREPARE`，binlog 里该事务完整且已刷盘。
3. 主库进程突然崩溃，客户端没收到提交回执（超时）。
4. 从库 I/O 线程已接收该 binlog，但 SQL 应用线程还在慢悠悠回放上一笔大事务。
5. 客户端带着原请求号 `e` 发起重试。

逐问核对你的答案：
- **主库重启后，订单 106 还在吗？库存剩几把？**
  在！因为步骤 2 中 redo 已 `PREPARE` 且 binlog 有完整持久事务，内部 2PC 恢复裁决必须**补齐提交**。最终共有 6 张订单，键盘占用 6 把，`available = 0`。
- **步骤 4 时从库列表查不到 106，能告诉用户“下单失败”吗？**
  绝对不能。从库只是还没回放完，列表为空不等于主库没提交。
- **步骤 5 重试进来，条件扣减返回 0 行，该怎么处理？**
  立刻 `ROLLBACK`，开新事务路由**主库**按 `(user_id=7, request_id='e')` 回查。查到 106 且商品、数量、报价一致，直接返回原订单成功；参数不一致则报请求号冲突。
- **如果把步骤 2 改成“binlog 没写完就断电”呢？**
  重启恢复会**回滚** 106，库存回到 2 把。如果业务层在 `COMMIT` 之前就提前通知了仓库，就会出现真实的“幽灵发货”——这就是为什么发仓库事件必须和订单写入放在同一本地事务（Outbox 表）里。

### 12.2 面试口试一：索引覆盖、ICP 与类型转换

```sql
SELECT id, created_at FROM orders
WHERE user_id = 7 AND status = 'NEW'
ORDER BY created_at DESC, id DESC LIMIT 2;
```

- **Q1**：在 5 行样本上走 `ix_feed(user_id, created_at, id, status)` 反向扫描，依次经过哪些记录？如果多查一个 `price_cent` 会怎样？
  **答**：从用户 7 区间末尾往回扫，依次看到 105（命中）→ 104（CANCELLED 跳过）→ 102（命中，凑够 2 条停止），根本不用读 101。原 SQL 所需列全在索引内，走覆盖索引零回表；多查 `price_cent` 后需要回表，开启 ICP 时会在二级索引里直接跳过 104，只对 105 和 102 回表 2 次。
- **Q2**：建了 `(user_id, status, created_at, id)` 后，能直接删掉 `ix_feed` 吗？
  **答**：不能盲目删。新索引适合“按状态筛选 + 时间倒序”，但如果有“查全部状态 + 时间倒序”的接口，新索引会因 `status` 分段导致额外 `filesort`，必须评估两个接口的流量和写入代价。
- **Q3**：`WHERE request_id = 123`（数字）为什么既可能变慢又可能查错？改成 `'123'` 就能命中 `uq_request` 吗？
  **答**：数字和字符串比较会触发隐式转浮点，`'0123'`、`'123a'` 都会等于 `123` 且破坏字符串索引排序；改成字符串 `'123'` 后语义正确了，但 `uq_request(user_id, request_id)` 最左列是 `user_id`，缺少 `user_id` 仍无法做唯一点查，且不同用户的请求号本就可重复。

### 12.3 面试口试二：MVCC 与 ReadView 时间线

- **Q1**：A 在 RR 下执行 `START TRANSACTION;`（未读表），B 插入 106 并提交，A 第一次普通读看到 106；接着 C 删除 106 并提交，A 再做一次普通读、再做一次 `FOR UPDATE` 读，后两次分别读到什么？如果 A 开头用的是 `WITH CONSISTENT SNAPSHOT` 呢？
  **答**：默认情况下 A 的 ReadView 在第一次普通读（B 提交后）才建立，所以 C 的删除对旧快照不可见，第二次普通读**仍看到 106**；第三次 `FOR UPDATE` 走当前读，看到 106 已被删除返回**空集**（且在 RR 下可能锁住缺失键间隙）。若开头用了 `WITH CONSISTENT SNAPSHOT`，快照建在 B 提交前，前两次普通读就都看不到 106，第三次当前读仍为空。
- **Q2**：某 ReadView 为 `m_ids = {21, 25}`、`L = 21`、`H = 30`（创建者未改此行）。某行版本链从新到旧是 `31 → 25 → 28 → 19`，此时 25 刚刚提交，应该返回哪个版本？
  **答**：返回 **`28`**。31 `>= H` 不可见；25 虽然刚提交，但 ReadView 创建时它在 `m_ids` 里（视图冻结不刷新），仍不可见；28 落在 `[21, 30)` 且不在 `m_ids` 中，可见并返回。

### 12.4 面试口试三：阻塞、死锁与间隙锁

- **Q1**：A 锁住键盘、在等鼠标；B 锁住鼠标、正在调一个迟迟不返回的外部 HTTP 接口。监控只看到 A 等 B，这是死锁吗？
  **答**：库内只有 `A → B` 单向边，不是数据库死锁，InnoDB 死锁检测不会介入（A 只能干等到 `innodb_lock_wait_timeout` 报 1205）。排查重点是查 `innodb_trx` 找到 B 的长事务，把外部 HTTP 调用移出数据库事务。如果外部接口又反过来等 A 返回，就会形成跨系统死锁。
- **Q2**：A 在 RR 执行 `WHERE sku = 15 FOR UPDATE` 返回空，B 插入 `16` 却卡住了。把隔离级别降到 RC 能解决吗？有什么代价？
  **答**：能解决——RR 下缺失键退化为 `(10, 20)` 间隙锁拦住了 16；降到 RC 后普通搜索不加间隙锁，插入 16 立刻成功。代价是失去事务内可重复读（两次普通读可能看到不同值与新行），如果业务依赖“范围锁定防并发插入”，需要改用唯一索引或父行锁兜底。

### 12.5 面试口试四：执行计划偏差与 `LEFT JOIN` 统计

- **Q1**：`EXPLAIN` 估测外层 5000 行、`filtered = 2%`，内层每次 3 行；`EXPLAIN ANALYZE` 实跑外层输出 1500 行，内层 `rows = 2, loops = 1500`。能说“内层实际扫描 3000 行，和估算差 10 倍”吗？
  **答**：不严谨！估算内层访问量是 `(5000 × 2%) × 3 = 300` 行，实跑内层**输出** `1500 × 2 = 3000` 行，但实际**扫描**行数可能比输出更多（被过滤掉的没算进输出）。能确定的是外层输出估算偏差了 15 倍（100 vs 1500），应排查统计信息或列相关性。
- **Q2**：统计“每个 SKU 的已支付件数”，没成交的 SKU 也要显示为 0：

```sql
SELECT s.sku, COALESCE(SUM(o.qty), 0) AS sold
FROM stock s
LEFT JOIN orders o ON o.sku = s.sku AND o.status = 'PAID'
GROUP BY s.sku ORDER BY s.sku;
-- 结果：10 → 3，20 → 0，30 → 0（把 status='PAID' 放到 WHERE 会把 20 和 30 全弄丢！）
```

### 12.6 上机结课验收清单

在干净的 `forge_shop` 基线上，亲手独立完成下面三项验证并记录 SQL 与结果：
1. **双人抢最后两把键盘**：A、B 用不同请求号分别扣 2 把，A 先不提交，B 阻塞等待；先测 A `ROLLBACK`（B 命中 1 行），再测 A `COMMIT`（B 命中 0 行并回滚），两边跑第 2 章对账 SQL 确认 `diff = 0`。
2. **同一请求重放分界**：用已成功订单的 `(user_id, request_id)` 重放，先保持参数一致（返回原订单），再把数量改成 1（拦截并报请求号参数冲突）。
3. **从库等待顺序反例**：画清楚“主库提交 → 从库接收 → 从库回放 → 建立读快照”四个时刻，说明为什么“先开 RR 事务再 `WAIT_FOR_EXECUTED_GTID_SET`”依然读不到新单，以及如何修正（先等完再开新事务）。

---

### 工单 417 · 没有收到提交回执，如何找回那笔订单 {#case-417}

工单 417 里，用户 417 买一把键盘，请求号是 `R417`。网关 100 ms 超时，工作线程在第 104 ms 才发出更新。客服查询订单列表时没有找到这一单，仓库也还没收到通知。现在再提交一次，会不会扣掉两把键盘？

我们直接在 `forge_shop` 实验库里把这次事故重放一遍。准备两个独立连接 A 和 B（都连同一个可写主库），沿用 `orders` 表上的 `UNIQUE(user_id, request_id)`。先确认基线干净：`sku = 10` 可售为 2，订单号 `941701`、`941702` 和请求 `(417, 'R417')` 均未被占用。

```sql
USE forge_shop;
SELECT @@server_uuid, CONNECTION_ID(), @@session.transaction_isolation;
SELECT available FROM stock WHERE sku = 10;
SELECT id, user_id, request_id, status FROM orders
WHERE id IN (941701, 941702) OR (user_id = 417 AND request_id = 'R417');
```

#### 第一幕：为什么“提交成功”和“客服查不到”同时为真

连接 B 扮演客服的长事务，先开启 RR 事务查一次并保持不提交：

```sql
-- 连接 B
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT id FROM orders WHERE user_id = 417 AND request_id = 'R417'; -- 返回空，建立 ReadView
```

连接 A 模拟超过网关超时阈值但仍在执行的下单线程（报价 12900 分），逐句执行并提交：

```sql
-- 连接 A
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND available >= 1;
SELECT ROW_COUNT() AS changed; -- 1
INSERT INTO orders
  (id, user_id, request_id, sku, qty, price_cent, status, created_at)
VALUES
  (941701, 417, 'R417', 10, 1, 12900, 'NEW', UTC_TIMESTAMP(6));
COMMIT;
```

假装最后 `COMMIT` 的回执包丢在网络里，客户端只看到超时。现在切回连接 B，连续跑一次普通读和一次加锁读：

```sql
-- 连接 B
SELECT id, status FROM orders WHERE user_id = 417 AND request_id = 'R417';            -- 依然为空！
SELECT id, status FROM orders WHERE user_id = 417 AND request_id = 'R417' FOR SHARE;  -- 941701, NEW！
ROLLBACK;
```

同一个库、同一个条件，第一条普通读沿用了 A 提交前冻结的 ReadView，所以还是空集；第二条 `FOR SHARE` 走当前读，立刻读到了已提交的 `941701`。实际客服确认流程应当结束旧只读事务，在主库开全新短事务查询。

#### 第二幕：唯一键拦住了第二张订单，却拦不住第二次扣库存

现在让连接 B 扮演**写错了异常处理**的重试线程：先扣库存，再尝试插订单 `941702`（复用原请求号 `R417`）。在客户端逐句执行，遇到 1062 报错后**先别回滚**，看看库存变成了多少：

```sql
-- 连接 B
START TRANSACTION;
UPDATE stock SET available = available - 1, ver = ver + 1
WHERE sku = 10 AND available >= 1;
SELECT ROW_COUNT() AS changed; -- 1（又扣掉了一把！）
INSERT INTO orders
  (id, user_id, request_id, sku, qty, price_cent, status, created_at)
VALUES
  (941702, 417, 'R417', 10, 1, 12900, 'NEW', UTC_TIMESTAMP(6));
-- 触发 uq_request 唯一键冲突，报错 1062！
```

此时立即检查当前事务里的库存，再显式回滚：

```sql
SELECT available AS own_uncommitted FROM stock WHERE sku = 10; -- 0！（前面扣的还在！）
ROLLBACK;
SELECT available AS confirmed FROM stock WHERE sku = 10;       -- 1（回滚后才救回来）
SELECT id, sku, qty, price_cent, status FROM orders
WHERE user_id = 417 AND request_id = 'R417';                   -- 只有 941701
```

如果 Java 代码 `catch` 了 1062 却让外层事务顺手提交了，表里**永远查不到重复订单**，但键盘会平白无故少 1 把！跑一次总量守恒对账 SQL 即可一眼验出缺口：

```sql
SELECT s.sku, s.initial_qty, s.available,
       COALESCE(SUM(CASE WHEN o.status IN ('NEW','PAID')
                         THEN o.qty ELSE 0 END), 0) AS reserved,
       s.initial_qty - s.available -
       COALESCE(SUM(CASE WHEN o.status IN ('NEW','PAID')
                         THEN o.qty ELSE 0 END), 0) AS gap
FROM stock AS s LEFT JOIN orders AS o ON o.sku = s.sku
WHERE s.sku = 10
GROUP BY s.sku, s.initial_qty, s.available;
```

初始 6 把，原有 4 把占用 + 941701 占 1 把 = 5 把，可售 1 把，`gap = 6 - 1 - 5 = 0`。若保留了第二次误扣，`gap` 就会变成 `1`。

<!--lab:my-case-->

#### 第三幕：新事务查不到，也还不能直接断定失败

如果 A 的事务还没决定提交还是回滚，B 在主库开全新快照查 `(417, 'R417')` 照样可能查到空集，但下一毫秒 A 就可能提交成功。所以处理“结果未知”的标准闭环是：**查不到时必须带着原请求号走受唯一键保护的下单流程，冲突就整笔回滚再回查**：

```mermaid
flowchart TD
    U[提交结果未知] --> Q[主库新事务按 user_id+request_id 查]
    Q -->|已存在| C{SKU/数量/报价与原请求一致?}
    Q -->|暂未查到| R[带原请求号走受保护下单流程]
    R -->|成功| O[返回订单]
    R -->|1062 冲突| B[整笔回滚当前事务]
    B --> Q
    R -->|再次超时| W[保留待确认状态，等待下次核查]
    C -->|一致| O
    C -->|不一致| X[报错：拒绝复用请求号]
```

图中回查循环必须带次数和总时间上限；同时要区分主键冲突和 `uq_request` 冲突，绝不能把撞了订单号的别人的单子返给当前用户。

**给客服的准确答复**：“原请求 `R417` 已成功生成订单 `941701`，当前状态为 `NEW`（待支付），键盘可售库存剩余 1 把。”注意不要越界答复“已付款”或“已发货”——那要分别查支付流水和出库单。

> **跨书实训 4 / 8**　[上一篇 · 一张延迟曲线能给垃圾回收定责吗](03-JVM.md#case-417)　·　[下一篇 · 重试遇到新价格，还算同一个请求吗](12-分布式基础.md#case-417)

### 12.7 按问题回到官方原始资料

遇到概念争议时，带着具体问题直接对照 MySQL 8.0 官方手册核验：

| 想核对的问题 | 官方文档入口 |
|---|---|
| 聚簇索引、二级索引与回表 | [Clustered and Secondary Indexes](https://dev.mysql.com/doc/refman/8.0/en/innodb-index-types.html) |
| 范围优化与索引条件下推（ICP） | [Range Optimization](https://dev.mysql.com/doc/refman/8.0/en/range-optimization.html) / [ICP](https://dev.mysql.com/doc/refman/8.0/en/index-condition-pushdown-optimization.html) |
| 一致性读与 MVCC 多版本 | [Consistent Nonlocking Reads](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html) / [InnoDB Multi-Versioning](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html) |
| 锁类型、加锁规则与锁等待表 | [InnoDB Locking](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking.html) / [data_lock_waits](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-data-lock-waits-table.html) |
| 1062 / 1205 / 1213 错误回滚范围 | [InnoDB Error Handling](https://dev.mysql.com/doc/refman/8.0/en/innodb-error-handling.html) |
| binlog 崩溃恢复、2PC 与 PITR | [The Binary Log](https://dev.mysql.com/doc/refman/8.0/en/binary-log.html) / [InnoDB Recovery](https://dev.mysql.com/doc/refman/8.0/en/innodb-recovery.html) |
| EXPLAIN / EXPLAIN ANALYZE 字段 | [EXPLAIN Output Format](https://dev.mysql.com/doc/refman/8.0/en/explain-output.html) |
