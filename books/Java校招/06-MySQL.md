# MySQL：索引、事务、MVCC 与优化

周五晚上，一款键盘只剩两把。顾客点了两次“购买”，页面先超时，再显示订单为空。仓库却收到了一张发货单。你接手这个 Java 接口，第一步会不会再扣一次库存？

这本课从这次超时讲起。我们要在数据库里留下足够的证据，让下一次请求能查明上一次发生了什么。

## 1. 怎么用这份笔记

先拿一张纸，画三栏，分别记下**客户端收到的答复、主库已提交的事实、另一个连接能看到的内容**。同一次下单，第一栏可以写“未知”，第二栏写“成功”，第三栏写“查不到”。每学完一章，试着给其中一处差异找出原因。最后要能写出恢复步骤，解释为什么不会多卖一把键盘。

### 实验桌上需要什么

使用可丢弃的独立 MySQL 8.0 实验库和两个能逐句执行 SQL 的客户端。选 8.0.22 或更高的 8.0 小版本，表全部用 InnoDB。这样可以同时练习已经生效的 [CHECK 约束](https://dev.mysql.com/doc/refman/8.0/en/create-table-check-constraints.html)、8.0.18 加入的 [EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.0/en/explain.html) 和较新的复制状态命令。连接已有实例即可。不要把实验指向业务库。

```sql
SELECT VERSION(), CONNECTION_ID(), DATABASE(),
       @@session.autocommit, @@session.transaction_isolation,
       @@session.sql_mode, @@innodb_page_size;
```

把两个连接命名为 A 和 B，检查连接号不同。刚登录时库名可以是 NULL。以下默认自动提交开启、严格模式开启，每轮并发实验都显式给出或约定隔离级别。若工具每点一次执行就重连，临时表会消失，事务和锁也会一起消失。若两个窗口共用一个连接，B 可能读到自己的修改。先排除这两种干扰。

### 读实验的约定

- 第 2 章的建库脚本在空环境执行一次。以后每开一个连接都先执行 `USE forge_shop;`。除明确说明的提交与复位外，练习写入用回滚收尾。建表、加索引等 DDL 单独做，许多 DDL 会[隐式提交](https://dev.mysql.com/doc/refman/8.0/en/implicit-commit.html)。
- 看见 A1、B1、A2，就按出现顺序切换窗口。遇到等待，让那个窗口停在那里，切回持锁窗口。不要直接全选整章运行。异常退出后在存活的两个窗口分别 `ROLLBACK;`，核对基线再继续。
- “应得 2 行”可以用样本逐行验算。“可能选择某索引”要在自己的实例记录计划。缓存冷热、统计信息、数据分布都能改变代价。本书给推算、预期和反例，不用虚构的毫秒数充当实测。
- 观察所有会话的锁和复制状态可能需要额外权限。普通练习账号可以先用等待与返回值验证推论。没有副本也能做第 9 章的故障推演。

第一遍先完成建表、条件扣减、双连接读写。第二遍给每条 SQL 标出访问哪棵树、在哪等待、读哪个版本。第三遍合上正文，尝试用第 12 章的证据独立写一份故障报告。

## 目录

| 章节 | 完成本章后能交付什么 |
|---|---|
| [2. 学习地图：MySQL 考什么](#2-学习地图mysql-考什么) | 一套能手算的订单样本 |
| [3. 架构与存储引擎](#3-架构与存储引擎) | 从连接到数据页的调用图 |
| [4. 索引与 B+ 树](#4-索引与-b-树) | 两种订单列表的索引设计 |
| [5. 事务与 ACID](#5-事务与-acid) | 可重试的下单路径 |
| [6. 并发问题与隔离级别](#6-并发问题与隔离级别) | 两个会话的可见性记录 |
| [7. MVCC 原理](#7-mvcc-原理) | 一条合法的历史版本链 |
| [8. 锁机制](#8-锁机制) | 等待图与死锁处理方案 |
| [9. 日志体系：binlog、redo log、undo log](#9-日志体系binlogredo-logundo-log) | 崩溃裁决表和副本排查步骤 |
| [10. SQL 优化](#10-sql-优化) | 一份可复核的计划对照 |
| [11. 分库分表](#11-分库分表) | 路由、迁移、对账方案 |
| [12. 高频自测题与参考资料](#12-高频自测题与参考资料) | 有证据的事故复盘 |

---

## 2. 学习地图：MySQL 考什么

### 2.1 把一句需求改写成可以检查的事实

“用户可以买键盘”太宽泛。先约定一张订单只买一种 SKU，即一种确定规格的商品。下单即占库存，支付不再扣，取消只释放一次。订单只有 NEW、PAID、CANCELLED 三种状态，本例只允许 NEW 转向另两种状态。没有补货和退货时，对每一种 SKU 都应成立：

**初始件数 = 可售件数 + 所有未取消订单的件数之和。**

另一个要求是同一用户用同一个请求号重试，至多生成一张订单。即使前一张已经取消，重放原请求也不能自动买一张新的。想重新购买就换请求号。前一个问题需要检查跨表的数量关系，后一个可以交给一棵唯一索引。把这两个要求混成“有事务就行”，以后很难定位超卖。

### 2.2 一行究竟代表什么

关系表有列和行。列规定每个属性能装什么，行代表一次具体事实。库存表一行对应一种商品，订单表一行对应一次被接受的购买请求。商品名可以改，SKU 编号保持稳定。金额用整数分记录成交单价，不能在查旧订单时乘今天的价格。时间统一写 UTC，`DATETIME(6)` 保存到微秒，写入端负责时区约定。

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

主键给行一个稳定身份，外键让订单只能引用存在的商品。`NOT NULL` 排除缺失值，`CHECK` 管一行里的合法组合。若只写 `CHECK(qty>0)` 却允许 NULL，未知结果也能通过检查。唯一键把请求号的作用域限定在用户内。接口只接受非空、无空格的 ASCII 字母数字及短横线，大小写有别，避免不同客户端对空白和大小写各自处理。订单号由示例显式给出，真实生成策略留到第 11 章。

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

先对账。键盘的 101、103、105 各占 1、2、1 件，104 已退回可售，故剩 2。鼠标的 102 占两件，剩 3。支架没有订单。注意 101 和 103 的请求号都是 a，用户不同，所以合法。104 和 105 时间相同，这个刻意留下的细节会让很多分页实现漏单。

### 2.3 写出第一张订单列表

```sql
SELECT id, created_at, qty * price_cent AS amount_cent
FROM orders
WHERE user_id=7 AND status<>'CANCELLED'
ORDER BY created_at DESC, id DESC
LIMIT 2;
```

按逻辑先找到订单，筛出 101、102、105，再按时间从晚到早排，同一时刻用较大的编号在前，取前两条。返回 105 的 19900 分、102 的 9800 分。`AS` 给表达式起了结果列名。不要在同层 WHERE 中直接使用这个别名，筛选时它还没有形成。物理上若索引本来就是所需顺序，执行器可能找到两条就停，根本不用把所有结果排完。

未支付时间用 `IS NULL` 判断。`paid_at = NULL` 的结果是未知，WHERE 只留真，所以一行也选不到。即使用 `IS NULL` 也包含已取消订单。业务想找待支付订单应直接筛 NEW。

#### 先让未知值出现在屏幕上

客服要一份“还没有在结算文件中出现的订单”。结算文件首列应该是订单号，但有一条解析失败，导进来是 NULL。先把文件压缩为 101、103、NULL 三行。我们知道 102 不等于前两个编号，能断定它与第三个也不同吗？

```sql
SELECT id, id=101 AS first_match, id=103 AS second_match,
       id IN (101,103,NULL) AS listed,
       id NOT IN (101,103,NULL) AS missing,
       paid_at IS NULL AS no_time
FROM orders ORDER BY id;
```

| id | first_match | second_match | listed | missing | no_time |
|---:|---:|---:|---:|---:|---:|
| 101 | 1 | 0 | 1 | 0 | 0 |
| 102 | 0 | 0 | NULL | NULL | 1 |
| 103 | 0 | 1 | 1 | 0 | 0 |
| 104 | 0 | 0 | NULL | NULL | 1 |
| 105 | 0 | 0 | NULL | NULL | 1 |

在 101 上，三个比较做 OR，有一个真，整个表达式已经为真。在 102 上，两个假和一个未知做 OR，答案未知。取反后仍然未知。若直接把 missing 对应的表达式放进 WHERE，五行全被滤掉。调试布尔条件时，先把条件搬到 SELECT 列里，常能看到哪一步把原本想保留的行变成了 NULL。参阅 [NULL 的行为](https://dev.mysql.com/doc/refman/8.0/en/working-with-null.html)与[比较运算符](https://dev.mysql.com/doc/refman/8.0/en/comparison-operators.html)。

把问题说得更精确一点。“没有一行能证明确实匹配”可以交给 NOT EXISTS。“所有流水都能成功识别，并且其中没有这笔”还要另加质量检查。下面同一份输入把这两件事放在两列里。

```sql
WITH bill AS (
  SELECT 101 AS oid UNION ALL SELECT 103 UNION ALL SELECT NULL
)
SELECT o.id,
       (SELECT COUNT(*) FROM bill WHERE oid IS NULL) AS rejects
FROM orders AS o
WHERE NOT EXISTS (SELECT 1 FROM bill AS b WHERE b.oid=o.id)
ORDER BY o.id;
```

对外层的 102，逐个试相等，没有一次得到真，内层返回零行，外层保留。对 101，找到一条就足以否决。结果是 102、104、105，每行 rejects 都是 1。它是文件级指标，不能把三行加成 3。若财务要拿这个结果确认漏收款，还需限定 PAID，并先修复无法识别的流水。NOT EXISTS 只能在给定的数据上回答问题。[EXISTS 的语义](https://dev.mysql.com/doc/refman/8.0/en/exists-and-not-exists-subqueries.html)

#### 同一列金额，分母可以有三种

```sql
SELECT COUNT(*) AS placed,
       COUNT(status='PAID') AS tempting,
       COUNT(CASE WHEN status='PAID' THEN 1 END) AS settled,
       AVG(CASE WHEN status='PAID' THEN qty*price_cent END) AS per_paid,
       AVG(CASE WHEN status='PAID' THEN qty*price_cent ELSE 0 END) AS per_created,
       SUM(CASE WHEN status='PAID' THEN qty*price_cent END)
       / NULLIF(SUM(CASE WHEN status='PAID' THEN qty END),0) AS per_piece
FROM orders;
```

先写下送入 AVG 的五个值。第一列是 `19900,NULL,37800,NULL,NULL`，和为 57700，实际参与平均的只有两笔，得 28850 分。补上 ELSE 0 后，和没变，分母变成五张创建过的单，得 11540 分。最后一列的分母换成三件，得约 19233.33 分。若直接对已支付行的 price_cent 做 AVG，会得到 19400 分，相当于让买一件和买两件的人各投一票。要问的是一件商品平均卖多少钱，两件那一单应投两票。

前三列是 5、5、2。COUNT 会数值为 0 的表达式，第二列把三次假也数了进去。去掉 ELSE 的 CASE 对未命中行产生 NULL，正好能让 COUNT 跳过。再给整句加 `WHERE sku=30`，前三列都为 0，后三列都为 NULL。即使写了 ELSE 0，空输入也没有任何一行能执行 ELSE。若再加 `GROUP BY sku`，整张结果连一行都没有。接口要区分“有一行，均值未定义”和“没有这个组”，否则 Java 取第一行就可能失败。参考[聚合函数处理空值的规则](https://dev.mysql.com/doc/refman/8.0/en/aggregate-functions.html)。

### 2.4 从两张表推导对账 SQL

```sql
SELECT s.sku, s.initial_qty, s.available,
       COUNT(o.id) AS active_orders,
       COALESCE(SUM(o.qty),0) AS held,
       s.initial_qty-s.available-COALESCE(SUM(o.qty),0) AS diff
FROM stock AS s
LEFT JOIN orders AS o
  ON o.sku=s.sku AND o.status<>'CANCELLED'
GROUP BY s.sku,s.initial_qty,s.available
ORDER BY s.sku;
```

先只看键盘。连接后左边的库存行重复三次，右边分别是 101、103、105。分组把三行折回一行，对右边的数量求和。若把左侧可售也写成 `SUM(s.available)` 就会把 2 加三遍。支架在 LEFT JOIN 后保留一行，右边各列全空，`COUNT(*)` 是 1，`COUNT(o.id)` 是 0，`SUM(o.qty)` 是 NULL。`COALESCE` 取第一个非空值，将它变成 0。

| sku | initial_qty | available | active_orders | held | diff |
|---|---:|---:|---:|---:|---:|
| 10 | 6 | 2 | 3 | 4 | 0 |
| 20 | 5 | 3 | 1 | 2 | 0 |
| 30 | 4 | 4 | 0 | 0 | 0 |

把右表状态条件移到 WHERE，支架会在分组前消失。如果某商品只有取消单，简单加 `OR o.id IS NULL` 也救不回来，因为它已经匹配到一条真实的取消单。需要保留哪些左行，应该在写连接条件时就想清楚。线上只看不平的账，可以在 ORDER BY 前加 `HAVING diff<>0`，聚合完成后再筛。

#### 一张订单的金额怎么凭空变成了六倍

现在对已支付订单另附两种明细。仓库为 103 分两包发货，客服给它加了三个标签。101 有一包且无标签。问商品成交额、包裹数和标签数。先克制住写 GROUP BY 的冲动，把连接后的每一行打印出来。这里的两张临时表只在当前连接使用，换窗口就看不到。

```sql
CREATE TEMPORARY TABLE parcel_lab (
  oid BIGINT, parcel_no INT, PRIMARY KEY(oid,parcel_no)
) ENGINE=InnoDB;
CREATE TEMPORARY TABLE tag_lab (
  oid BIGINT, tag_no INT, PRIMARY KEY(oid,tag_no)
) ENGINE=InnoDB;
INSERT INTO parcel_lab VALUES (101,1),(103,1),(103,2);
INSERT INTO tag_lab VALUES (103,7),(103,8),(103,9);

SELECT o.id,p.parcel_no,t.tag_no,o.qty*o.price_cent AS cents
FROM orders o
LEFT JOIN parcel_lab p ON p.oid=o.id
LEFT JOIN tag_lab t ON t.oid=o.id
WHERE o.status='PAID'
ORDER BY o.id,p.parcel_no,t.tag_no;
```

```text
订单       接包裹后       再接标签后                 金额列
101       1             (1,NULL)                 19900 一次
103       1             (1,7) (1,8) (1,9)        37800 三次
          2             (2,7) (2,8) (2,9)        37800 三次
```

第二次连接拿到的是第一次的输出。只用订单号连接，两个包裹各自都能配到全部三个标签。若某张订单有 p 个包裹和 t 个标签，两次独立左连接给它留下 `max(1,p) × max(1,t)` 行。两个明细表各自的主键都完全合法。把上面 SELECT 的输出列改成 `SUM(o.qty*o.price_cent), COUNT(p.parcel_no), COUNT(t.tag_no)` 并去掉排序，会得到 246700、7、6。后两项分别把 103 的每个包裹数了三遍、每个标签数了两遍。

有人提出 SUM(DISTINCT 金额)。原样本上碰巧通过。用下面这个很小的反例试试。105 是未付款单，故此处改问两张指定单的**下单金额**，不改状态。

```sql
SELECT SUM(qty*price_cent), SUM(DISTINCT qty*price_cent)
FROM orders WHERE id IN (101,105);
```

两张各 19900，正确合计 39800，按金额去重剩 19900。要让订单金额只出现一次，应该保证进入求和的每张订单恰有一行。先沿每条一对多关系分别收起明细。

```sql
WITH packages AS (
  SELECT oid,COUNT(*) AS n FROM parcel_lab GROUP BY oid
), labels AS (
  SELECT oid,COUNT(*) AS n FROM tag_lab GROUP BY oid
), one_order AS (
  SELECT o.id,o.qty*o.price_cent AS cents,
         COALESCE(p.n,0) AS parcels,COALESCE(t.n,0) AS tags
  FROM orders o
  LEFT JOIN packages p ON p.oid=o.id
  LEFT JOIN labels t ON t.oid=o.id
  WHERE o.status='PAID'
)
SELECT COUNT(*) AS rows_in,COUNT(DISTINCT id) AS ids_in,
       SUM(cents),SUM(parcels),SUM(tags)
FROM one_order;
```

先把最后两行换成 `SELECT * FROM one_order ORDER BY id;` 验中间结果，应见 (101,19900,1,0)、(103,37800,2,3)。恢复汇总得 2、2、57700、3、3。前两个数相等只证明没有重复，若误用内连接丢了 101，它们也会相等。还要与原始 PAID 的主键集合比较。对于仅要求“至少有一个包裹”的报表，直接用 EXISTS 表达资格，根本不需要把包裹带进金额的输入行。[连接语义](https://dev.mysql.com/doc/refman/8.0/en/join.html)

```sql
DROP TEMPORARY TABLE parcel_lab,tag_lab;
```

### 2.5 每人最新一单为什么不能直接取最大编号

```sql
WITH ranked AS (
  SELECT user_id,id,created_at,status,
         ROW_NUMBER() OVER (
           PARTITION BY user_id ORDER BY created_at DESC,id DESC
         ) AS rn
  FROM orders
)
SELECT user_id,id,status FROM ranked WHERE rn=1 ORDER BY user_id;
```

WITH 给中间结果起名字。窗口函数保留明细，在每位用户内从 1 编号，外层只拿第一条，得到 7 的 105 和 8 的 103。导入旧订单时，较大的编号完全可能对应较早时间。分别取 `MAX(id)` 和 `MAX(created_at)` 甚至会拼出一张不存在的订单。

**练习。** “每人最近一笔已支付”和“最近一笔恰好已支付的人”如何改？再算全店成交额。

**解。** 前者在内层 FROM 后先筛 PAID，再编号，7 回到 101，8 仍是 103。后者在外层给 `rn=1` 再加支付条件，只剩 8。成交额用 `SELECT SUM(qty*price_cent) FROM orders WHERE status='PAID';`，即 19900 加两份 18900，共 57700 分。统计件数、订单数、成交分数分别是 3、2、57700。把统计单位写进列名能防止后续报表用错。

#### 把一笔订单放回它所在的窗口

产品要在用户 7 的每张订单旁显示“当时已经创建了多少分的订单”。这里按创建事件累加，取消也保留原始下单金额。如果要显示历史时点的有效占用，仅凭今天的 status 还缺取消发生时间。先确定现有列能回答哪个问题。

```sql
SELECT id,created_at,qty*price_cent AS cents,
       SUM(qty*price_cent) OVER (ORDER BY created_at) AS through_time,
       SUM(qty*price_cent) OVER (
         ORDER BY created_at,id
         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS through_row,
       LAG(id) OVER (ORDER BY created_at,id) AS prev_id
FROM orders WHERE user_id=7
ORDER BY created_at,id;
```

| id | cents | through_time | through_row | prev_id |
|---:|---:|---:|---:|---:|
| 101 | 19900 | 19900 | 19900 | NULL |
| 102 | 9800 | 29700 | 29700 | 101 |
| 104 | 19900 | 69500 | 49600 | 102 |
| 105 | 19900 | 69500 | 69500 | 104 |

把手指停在 104。第一扇窗口只按时间排序。对这种带 ORDER BY、没有显式边框的 SUM，默认 RANGE 到当前排序值的所有同伴为止。105 的时间一样，已经算进来。第二扇窗口按时间和编号排出唯一顺序，ROWS 数到当前行就停，故只加了第一个 19900。只把 RANGE 换成 ROWS 却不加 id，仍然没约定同刻谁先累加。只改最外面的排序也无济于事，它只能调整算完的行如何展示。[窗口边框定义](https://dev.mysql.com/doc/refman/8.0/en/window-functions-frames.html)

再把要求改成“按天列出新建金额最大的两天，并附截至当天的累计”。这次一行代表一天。先在纸上把 3 日两笔合成 39800，再决定窗口要走过几行。

```sql
WITH daily AS (
  SELECT DATE(created_at) AS d,SUM(qty*price_cent) AS cents
  FROM orders WHERE user_id=7
  GROUP BY DATE(created_at)
), measured AS (
  SELECT d,cents,SUM(cents) OVER (ORDER BY d) AS running,
         ROW_NUMBER() OVER (ORDER BY cents DESC,d) AS place_no
  FROM daily
)
SELECT d,cents,running FROM measured WHERE place_no<=2 ORDER BY d;
```

```text
五张订单 → 限用户后四张 → 按天三组 → 两个窗口各看三行
日期         当日       累计       金额名次
05-01       19900     19900        2
05-02        9800     29700        3
05-03       39800     69500        1
外层筛名次 → 留 1 日与 3 日 → 按日期展示
```

3 日仍显示 69500，2 日虽然没上榜，它的金额参加了累计。若在 daily 里先写 `HAVING SUM(qty*price_cent)>=10000`，2 日在进入窗口前已经消失，3 日变成 59700。若把 place_no 的条件移进 measured 同层 WHERE，会遇到列不可见的错误，直接写窗口表达式又会因使用位置不合法而报错。先生成带名次的关系，再把它当下一层的输入。这里的层次描述[窗口的逻辑求值次序](https://dev.mysql.com/doc/refman/8.0/en/window-functions-usage.html)，无需假定服务器为每个名字都建一张磁盘表。

给自己留一个改题练习。若产品要“所有并列第一的订单”，在 7 的四张单中按金额倒排，用 `RANK() OVER (ORDER BY qty*price_cent DESC)` 得 1、1、1、4，前三名对应 101、104、105。窗口内若再加 id，三个金额相同的同伴就被拆散。需要稳定展示同分者时，把编号放到外层排序里。

## 3. 架构与存储引擎

### 3.1 先把一条查询送进服务器

Java 线程从连接池借到一个连接，准备按请求号查订单。这个“借”字很重要。一次 HTTP 调用、一个 Java 线程、一条 MySQL 会话、一个数据库事务各有自己的寿命。连接池复用物理连接，同一次调用若从不同数据源取连接，也可能跨两个会话。事务依附于连接。第一句扣库存用 A，第二句写订单用 B，在 A 上回滚无法撤销 B 已提交的插入。

```sql
PREPARE lookup_order FROM
  'SELECT id,status FROM orders WHERE user_id=? AND request_id=?';
SET @u=7, @r='a';
EXECUTE lookup_order USING @u,@r;
SET @u=8;
EXECUTE lookup_order USING @u,@r;
DEALLOCATE PREPARE lookup_order;
```

依次得到 101 和 103，状态都是 PAID。问号是值的位置，绑定后不会把值里的引号当作新 SQL。表名、排序方向不能这样绑定，动态排序要从程序预设的有限选项选择。这个实验直接使用服务器预处理语法。JDBC 的 PreparedStatement 是否走服务端预处理还取决于驱动配置，不能从 Java 类名反推网络交互次数。

```mermaid
sequenceDiagram
    participant J as 应用
    participant S as Server
    participant I as InnoDB
    participant P as 缓冲池
    J->>S: 绑定用户与请求号
    S->>S: 解析并验权
    S->>S: 比较访问路径
    S->>I: 按唯一键定位
    I->>P: 取索引页
    P-->>I: 返回页
    I-->>S: 返回可见记录
    S-->>J: 投影列与结束状态
```

图把准备与执行合在一起。建立连接时已经完成身份认证。进入语句处理后，词法和语法分析把文本变成结构，名称解析确认 `status` 属于哪张表，权限检查限制可读对象。优化器比较扫描、索引查找、连接顺序等候选方案，执行器按计划向存储引擎要记录。谓词有的可提前交给引擎，有的在上层过滤。应用还要收完结果、解码、映射成对象并归还连接。

试着把 `status` 写成 `state_missing`，再把 `@r` 改成不存在的请求号。前者连列名都无法解析，后者走完合法查询得到空集。第三种情况是连接池耗尽，线程迟迟拿不到连接，服务器端甚至看不到这条语句。排查“查不到订单”时，这三种现象要分开记录。

<!--lab:my-pipeline-->

### 3.2 表的引擎改变了哪些承诺

```sql
SHOW ENGINES;
SELECT table_name,engine,table_rows,data_length,index_length
FROM information_schema.tables
WHERE table_schema=DATABASE() AND table_name IN ('stock','orders');
SHOW INDEX FROM orders;
```

确认两张表都是 InnoDB。`SHOW INDEX` 每一行描述一个索引列，按 Key_name 和 Seq_in_index 拼起来才是一棵索引。Cardinality 是不同值数量的估计。`table_rows` 也是 InnoDB 估计值，不能拿它和财务逐单核对。新表统计可能还没更新。

| 订单系统的问题 | InnoDB | MyISAM |
|---|---|---|
| 第二步失败能撤销第一步吗 | 同一事务可回滚 | 不支持事务回滚 |
| 两个用户改不同键会怎样 | 常可并发，受访问范围等影响 | 写通常需要表级锁 |
| 通过主键找到什么 | 聚簇叶记录 | 索引中的数据位置 |
| 外键能拦住无商品订单吗 | 能执行外键约束 | 不提供相同保障 |
| 异常退出怎么办 | 利用日志恢复事务状态 | 可能需要检查和修复表 |

假设库存用 InnoDB，订单用不支持回滚的引擎。两张表都写完后业务验证失败，回滚能把库存恢复，订单却留了下来。接口日志里可以清清楚楚出现 ROLLBACK，这仍是一笔坏账。迁移老系统时先核实真实表定义，别只看默认引擎。

#### 请求号从 Java 到唯一索引，哪里决定相等

把 `R7` 和 `r7` 发给两个程序，一个用区分大小写的映射表，一个把所有输入转成小写，它们对“收到几个请求”会给出不同答案。现在把数据库也加进来。字符集决定哪些字符可以表示以及如何编码，排序规则决定怎样比较字符序列。即使磁盘装下两个不同的字节串，建唯一索引时也可能只允许存一条。

先看线路，再看落点。以下在能发送 UTF-8 的客户端执行。若终端编码不明，第二句用十六进制构造字符，可以把键盘输入的影响暂时排除。

```sql
SELECT @@session.character_set_client,@@session.character_set_connection,
       @@session.character_set_results,@@session.collation_connection;
SELECT HEX(x),CHAR_LENGTH(x),LENGTH(x)
FROM (SELECT CONVERT(0xE994AEE79B98 USING utf8mb4) AS x) AS sample;
SELECT column_name,column_type,character_set_name,collation_name
FROM information_schema.columns
WHERE table_schema='forge_shop' AND table_name='orders'
  AND column_name IN ('request_id','status','id');
SELECT collation_name,pad_attribute FROM information_schema.collations
WHERE collation_name IN ('ascii_bin','utf8mb4_bin','utf8mb4_0900_ai_ci',
                         'utf8mb4_0900_bin');
```

第二句是“键盘”的 UTF-8 表示，E994AE 与 E79B98 各三个字节。应见字符数 2、字节数 6。若 HEX 对而显示错，优先沿结果编码和终端解码排查。若入库前就已误解码，单改显示编码不会修复表里错误的字节。id 是数字列，两项字符属性为空。两个文本列都显式选了 ascii_bin，库默认的 utf8mb4 不会覆盖列自己的定义。[连接字符集协商](https://dev.mysql.com/doc/refman/8.0/en/charset-connection.html)解释了为什么只看建库语句无法诊断乱码。

```text
客户端编码出的字节
    ↓ 按 character_set_client 理解
服务器里的字符常量
    ↓ 连接字符集转换，写入时再适配目标列
列能表示的字符
    ↓ 按列的比较规则检查复合键
插入成功或者与已有用户请求冲突
```

这张图只跟踪普通文本写入。参数绑定、显式字符集引入符和表达式比较时还要看实际类型。下面用引入符限定常量，再显式给出比较规则，免得测试实际测到的是连接默认值。

```sql
SELECT _ascii'R7' COLLATE ascii_bin = _ascii'r7' AS same_case,
       _ascii'R7' COLLATE ascii_bin = _ascii'R7 ' AS same_tail,
       _utf8mb4'R7' COLLATE utf8mb4_0900_ai_ci = _utf8mb4'r7' AS folded,
       _utf8mb4'R7' COLLATE utf8mb4_0900_bin = _utf8mb4'R7 ' AS new_tail,
       X'5237'=X'523720' AS same_bytes;
```

应读到 0、1、1、0、0。最容易错的是第二格。ascii_bin 是非二进制字符串的一种排序规则，PAD SPACE 比较时会忽略尾随空格。utf8mb4_0900_bin 在本课版本中属于 NO PAD。字节串比较又是另一种语义。不要凭名字里都有 bin 就预测尾空格的结果。还要分清“能保存”与“能区分”。VARCHAR 可以保留尾空格，照样可能在比较时把它忽略。[二进制字符串与 _bin 排序规则](https://dev.mysql.com/doc/refman/8.0/en/charset-binary-collations.html)

#### 把报错当作接口的验收用例

```sql
CREATE TEMPORARY TABLE token_lab (
  uid BIGINT NOT NULL,
  token VARCHAR(40) CHARACTER SET ascii COLLATE ascii_bin,
  UNIQUE KEY uq(uid,token)
) ENGINE=InnoDB;
INSERT INTO token_lab VALUES (7,'R7'),(7,'r7'),(8,'R7'),(7,NULL),(7,NULL);
SELECT uid,HEX(token),LENGTH(token) FROM token_lab ORDER BY uid,HEX(token);
SELECT COUNT(*),COUNT(token),COUNT(DISTINCT token) FROM token_lab;
```

应得 5、3、2。按用户分开，7 有两个可以比较的不同文本，8 又用了一次 R7。这里故意让 token 可空。唯一索引允许多条包含 NULL 的键，漏传请求号就失去预期的保护。正式 orders 的 NOT NULL 由此而来。接着单独执行这一句，预期 1062。

```sql
INSERT INTO token_lab VALUES (7,'R7 ');
```

为了确定冲突来自比较规则而非截断，在不同用户下存入同样的文本。

```sql
INSERT INTO token_lab VALUES (9,'R7 ');
SELECT HEX(token),LENGTH(token),token='R7'
FROM token_lab WHERE uid=9;
SELECT uid,CONVERT(token USING utf8mb4) COLLATE utf8mb4_0900_ai_ci AS future_key,
       COUNT(*) AS copies,GROUP_CONCAT(HEX(token) ORDER BY HEX(token)) AS originals
FROM token_lab WHERE token IS NOT NULL
GROUP BY uid,future_key HAVING COUNT(*)>1;
DROP TEMPORARY TABLE token_lab;
```

第一组为 523720、3、1。第二组模拟把请求号改成大小写不敏感的文本，发现用户 7 的 5237 与 7237 将挤到同一个键上。组名显示哪一种大小写不重要，核对 HEX 列。若直接改表重建唯一键，DDL 可能失败。若先在应用里一律转小写，又会把两个已有请求误认成一次。迁移之前先处理历史冲突、明确新旧客户端如何查回各自的订单，再安排切换。

还有两种容易漏掉的输入。空串是一个非空值，NOT NULL 不拦它。超长输入若在接口层先截成 40 字符，两个不同的请求可能被截成同一个。应对原值执行完整格式和长度校验，并在严格模式下用超过 40 位的纯数字串单独试写，预期出现 Data too long。若协议本来传递任意字节，可评估 VARBINARY 和按字节绑定，另行规定编码与长度。仅把唯一索引缩成前十位会强制前十位也不能重复，反而拒绝更多合法请求。[唯一索引与前缀](https://dev.mysql.com/doc/refman/8.0/en/create-index.html)

### 3.3 一页如何从磁盘走到查询结果

把一本很厚的仓库台账看成按编号排列的页。客户端只想要一行，引擎却往往以页为单位装入缓冲池。InnoDB 默认页大小 16 KiB，实际看 `@@innodb_page_size`。同页其他行也随之进入内存。下一条请求访问相邻编号，可能直接在内存完成。若总是随机访问远处分散的记录，缓存容量相同，效果却大不一样。

```mermaid
flowchart LR
    %% narrow: TD
    Q[找页号] --> H{页在内存}
    H -->|是| B[缓冲池]
    H -->|否| F[表空间读页]
    F --> B
    B --> R[检查记录]
    B --> W[修改成脏页]
    W --> D[后台刷页]
    D --> F2[表空间]
```

缓冲池保存数据页和索引页。内存中的页比磁盘新就叫脏页，脏指尚未写回，和读到了未提交数据的“脏读”是两个概念。修改一行还会产生恢复所需的日志，日志缓冲区和缓冲池各有工作。提交可以先确保必要日志持久，再由后台分批写页。第 9 章会解释为何一个未提交事务的修改甚至可以先出现在磁盘页里。

缓冲池也会面临淘汰。InnoDB 用分区的近似 LRU 管理冷热页，新读入的页通常先放在较老区域，降低一次大扫描把频繁访问的页全部挤走的风险。它无法消除所有污染。后台报表扫过整个订单历史后，前台单点查询突然增加物理读，就要查工作集是否超出内存。[缓冲池原理](https://dev.mysql.com/doc/refman/8.0/en/innodb-buffer-pool.html)

```sql
SHOW GLOBAL STATUS WHERE Variable_name IN
 ('Innodb_buffer_pool_read_requests','Innodb_buffer_pool_reads',
  'Innodb_buffer_pool_pages_dirty');
SELECT id,status FROM orders WHERE user_id=7 AND request_id='a';
SELECT id,status FROM orders WHERE user_id=7 AND request_id='a';
SHOW GLOBAL STATUS WHERE Variable_name IN
 ('Innodb_buffer_pool_read_requests','Innodb_buffer_pool_reads',
  'Innodb_buffer_pool_pages_dirty');
```

第一项累计逻辑读请求，第二项记录缓冲池无法满足而需要读取的次数，第三项是当前脏页数量。前两项看差，第三项看水位。若一个独占观察窗口内前两项分别增加 1000 和 5，粗略命中比例为 `1-5/1000=99.5%`。没有读请求时分母为零，不能算。刚插过样本，第一次查也可能没有新增物理读。这些是全局指标，含其他连接活动，不能据此断言某条 SQL 读了几页。

<!--lab:my-pool-->

### 3.4 一次延迟要拆成几段量

连接池等待 80 ms、数据库往返 15 ms、Java 做序列化 5 ms，串行合计 100 ms。即使把往返压到零也只能省 15 ms。这是预算推演。实际要在借连接前后、执行前后、消费最后一行后及归还时分别打点，驱动可能提前缓存结果。使用同一个请求号关联日志，记录参数类别和返回行数，避免记录用户敏感数据。

**练习。** 连续查两次，第二次很快。能证明 Server 缓存了 SELECT 结果吗？若第一次查到 PAID，第二次一定仍是 PAID 吗？

**解。** [MySQL 8.0 移除功能说明](https://dev.mysql.com/doc/refman/8.0/en/mysql-nutshell.html)列出了旧的查询缓存。页已在缓冲池、连接已建立、Java 已完成类加载都可能省时。第二次仍需根据当前事务判断可见性。按本课状态机 PAID 是终态，正常业务不会再改它，但这来自业务约束。若第一次读到 NEW，两次自动提交查询中间有人付款，就可能先 NEW 后 PAID。性能上的复用与结果的一致性分属两条推理链。

#### 查到了一行，为什么连接还没有归还

先把“查完”拆成服务器产生最后一行、驱动读完结果、应用关闭资源三个时刻。为了看清会话边界，用 A 和 B 两个已选库且自动提交的连接做一次带名字的准备。两边先执行 `SELECT CONNECTION_ID(),DATABASE();`。A 执行以下语句，暂时不要释放。

```sql
PREPARE by_sku_lab FROM
 'SELECT id,qty FROM orders WHERE sku=? ORDER BY id';
SET @item=10;
EXECUTE by_sku_lab USING @item;
```

A 得 (101,1)、(103,2)、(104,1)、(105,1)。这个查询包含取消单，返回四行，件数合计五，不能直接拿五去核账。现在让 B 分别执行 `SET @item=20;` 和 `EXECUTE by_sku_lab USING @item;`，应报 Unknown prepared statement handler。即使库名、登录名、SQL 文本完全一致，名字仍属于 A 的会话。回到 A 再执行一次，仍是键盘四行。最后在 A 执行 `DEALLOCATE PREPARE by_sku_lab;`。参阅[服务端 PREPARE 的作用域](https://dev.mysql.com/doc/refman/8.0/en/prepare.html)。

如果连接池有 10 个物理连接，每个请求独占一个连接，平均持有 50 ms，长期每秒完成 160 个请求，平均占用约为 `160×0.05=8` 个连接。推导可以从一秒内所有请求合计占用的 8 个连接秒理解。若每次在归还前又等外部接口 30 ms，同样流量需要 12.8 个连接。即使所有 SQL 都没变，10 个连接在每次持有 80 ms 的理想连续服务下也只够约 125 次每秒，排队会增长。这个模型假定一次请求只借一次、无其他瓶颈，平均占用低于上限也不能保证突发时不排队。

怎样拿一条慢请求验证？用同一单调时钟，在 0、38、42、47、87 ms 分别记录申请、借到、执行方法返回、遍历结束、归还。申请等了 38，实际持有 49，其中最后 40 落在遍历之后。若结果已经复制到普通对象且事务已结束，把无关的远程调用移出连接作用域，才可能收回这 40。若正在流式读结果，提前关闭连接会让遍历失败。测量时注明驱动取数配置，并把连接号与数据库观测关联。不能用客户端的 42 减服务器某个时钟的 38 来算网络时间。

#### 认领自己的那条数据库记录

上面的 49 ms 里，服务器究竟工作了多久？去服务器找语句记录之前，先明确自己要找的三个编号。连接号回答哪一个客户端，会话对应的 THREAD_ID 帮助连接 Performance Schema 的表，而 EVENT_ID 只有和线程放在一起才标识那次事件。两次执行同一个 SQL 文本也要分得开。

先在 A 执行下面两句，记下第一句的连接号，然后让 A 保持空闲。实验参数选了不会碰到数量歧义的用户 7。注释用于识别这次练习，若客户端删除注释，也能从查询列别名定位。

```sql
SELECT CONNECTION_ID() AS app_conn;
SELECT /* forge_trace_a */ id AS trace_order,qty*price_cent AS cents
FROM orders WHERE user_id=7 AND status='NEW' ORDER BY id;
```

A 应收到 (102,9800)、(105,19900)。在 B 把示例的 123 换成刚记下的数字，先核对是否开了短历史。无查看权限时保留应用输出，跳过本节观测。不要为完成作业临时打开生产实例的全局采集。

```sql
SELECT name,enabled FROM performance_schema.setup_consumers
WHERE name IN ('events_statements_current','events_statements_history');
SET @app_conn=123;
SELECT thread_id,processlist_id,processlist_db,processlist_command,
       instrumented,history
FROM performance_schema.threads WHERE processlist_id=@app_conn;
SELECT e.thread_id,e.event_id,e.sql_text,e.rows_sent,e.rows_examined,
       e.mysql_errno,e.warnings,ROUND(e.timer_wait/1000000000,3) AS elapsed_ms
FROM performance_schema.events_statements_history e
JOIN performance_schema.threads t ON t.thread_id=e.thread_id
WHERE t.processlist_id=@app_conn
ORDER BY e.event_id DESC LIMIT 8;
```

不要直接截取第一行。某些 GUI 会附加查询或自动提交命令，先在 SQL_TEXT 中找到 trace_order，再看相同记录的字段。无错误时 MYSQL_ERRNO 应为 0，ROWS_SENT 为 2。若检查行多于 2，说明产生两条输出之前还检查过其他行。若恰好为 2，也未证明只读了两条索引记录。ROWS_EXAMINED 是 Server 层的度量，不含存储引擎内部所有处理。更不能从 2 行得出 2 次磁盘读。

换一个问题。把 A 的筛选改成 `user_id=7 AND status='PAID' AND id=105`，再到 B 看，结果应是 0 行且没有错误。第三次在 A 把投影中的 qty 拼成 qty_missing，服务器通常报 1054，B 在启用相应采集的前提下可以看到非零错误号。三个事件可以有相似的 SQL 文本，调用方却要分别处理列表、合法空结果和查询失败。若代码把异常吞掉统一返回空数组，事后只能借这种独立观测找回区别。

| 看到的现象 | 先验证 | 尚不能断言 |
|---|---|---|
| 找不到 A 对应的线程 | 是否连到同一 UUID，A 是否已经重连 | 客户端从未发送请求 |
| 线程在，历史空 | 消费器、线程历史开关、保留条数 | 服务器没有执行 SQL |
| 历史里的计时很短，客户端很慢 | 获取连接、结果消费、归还与请求排队 | 数据库必须加一棵新索引 |
| 找到错误号，业务却返回空列表 | 同一请求的异常转换和回退逻辑 | 商品本来就没有订单 |

历史表按线程保留有界的近期已结束事件，线程退出后相关短历史也会消失。若语句尚在执行，应该观察 current 表，不能靠反复刷新 history 推断进度。计时列按皮秒显示，除以十亿换算毫秒。计时未启用时应保留 NULL，别把它填成“执行用了零毫秒”。应用计时和服务器事件可能覆盖相同时间段，不能把它们再相加。[线程与连接号](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-threads-table.html)、[语句事件表的保留范围](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-statement-tables.html)和[计数与计时字段](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-events-statements-current-table.html)

拿着这张表再看下一章的问题。若在相同参数、相同输出下，检查量从数万行降到几十行，而总请求延迟几乎不变，仍有可能是一次有价值的优化。前者说明服务器少做了一部分工作，后者提示这次请求的大头落在别处。要同时报告两种结果，才能决定下一轮该追索引路径还是连接生命周期。

## 4. 索引与 B+ 树

### 4.1 从一页开始造一棵树

假设订单已经积累到一千万条。查 105 号订单，逐页读到目标的办法在最坏情况下要读完整张表。若把每一页的最小键和页号抄到一张目录页，就能先找“不大于 105 的最后一个入口”，再去那页找记录。目录也放不下时，给目录再做目录。不断重复，最上方只需一页，称为根。所有数据入口都走到同一层叶子，这就是理解平衡多路树的起点。

```mermaid
flowchart TB
    R[根页] --> I[左目录]
    R --> J[右目录]
    I --> A[101 至 103]
    I --> B[104 至 106]
    J --> C[107 至 109]
    J --> D[110 至 112]
    A <--> B
    B <--> C
    C <--> D
```

示意图用扩展编号，页容量故意画小。查 105 走根、左目录、第二个叶页。查 105 到 108，找到 105 后顺着叶页链走到下一页，越过 108 停止。B+ 树把完整的数据记录或索引条目集中在叶层，内部节点主要存分隔键和子页指针。相同页预算下，内部节点可以容纳许多入口。若只考虑二叉平衡树，每次分两路，逻辑层数更深。哈希能擅长等值查找，却无法靠相邻桶直接读出时间区间。选择树结构要同时看页大小、范围和排序需求。

<!--lab:my-seek-->

再把一个叶页放大。页头维护记录数等信息，页内有记录区、可用空间和页目录。记录有序的含义是能沿键顺序遍历，字节位置不必一条紧挨一条按键排好。页目录用槽指向记录组的边界，查找时先二分定位组，再沿记录链做短距离比较。页内找记录是内存计算，树上换页才可能要向存储设备要数据。超长变长字段还可能放在页外，因此“叶子有整行”说的是能从聚簇记录还原行，不能据此推断大文本必在同页。

<!--lab:my-directory-->

### 4.2 自己估一次树高

假设每页扣掉管理空间和预留后，有 14000 字节用于条目。内部条目含键、指针和开销，假设平均 20 字节，扇出约 700。聚簇叶记录假设平均 200 字节，每页约 70 行。根也算一层：

| 层数 | 叶页上限模型 | 行数估计 |
|---|---:|---:|
| 1 | 1 | 70 |
| 2 | 700 | 49000 |
| 3 | 700 × 700 | 34300000 |

一千万行约需 `ceil(10000000/70)=142858` 个叶页，上一层需 `ceil(142858/700)=205` 页，一页根能容纳 205 个入口。若每行翻倍为 400 字节，每页约 35 行，三层估计容量降到 1715 万行。实际页填充、主键宽度、删除空洞、行格式都会改变结果。这只是容量模型，三层也不等于三次磁盘 I/O。根和上层常驻内存时可能只缺一个叶页。

<!--lab:my-height-->

插入一条中间键时，先找目标叶页。空间不足时可能整理页或分裂，把部分记录迁到新页，父页补入口，极端时一直分裂到根。大体递增的键让插入集中在右端，通常有较好的局部性，高并发也可能争用最右页。随机宽主键会在许多页间跳转，增加工作集。选主键时一起估算写入并发和每棵二级索引的空间。

<!--lab:my-split-->

### 4.3 为什么查请求号要经过两棵树

InnoDB 先用显式主键组织聚簇索引。没有主键时找第一个所有列都非空的唯一索引，再没有才生成隐藏行 ID。每张表只有一种这样的行组织方式。二级索引叶条目携带定位所需的主键列，已经显式包含的主键列无需重复追加。[聚簇和二级索引](https://dev.mysql.com/doc/refman/8.0/en/innodb-index-types.html)

```mermaid
flowchart LR
    %% narrow: TD
    K[用户7 请求a] --> U[唯一二级索引]
    U --> P[主键101]
    P --> C[聚簇索引]
    C --> V[状态与单价]
    P --> O[仅返回编号]
```

```sql
EXPLAIN SELECT id FROM orders WHERE user_id=7 AND request_id='a';
EXPLAIN SELECT id,price_cent FROM orders
WHERE user_id=7 AND request_id='a';
SELECT id,price_cent FROM orders WHERE id=101;
```

第一条可以从 `uq_request` 里拿到编号。第二条还需要单价，若用这棵树定位，需拿 101 再查聚簇树，这一步叫回表。第三条直接按主键定位。相同原理也解释了常见的小题：表 `t(a,b,c)` 以 b 为主键并给 a 建二级索引，`SELECT b FROM t WHERE a=1` 可被覆盖，`SELECT *` 还缺 c。

覆盖是**查询需要的列与某个索引的关系**，包括过滤、排序与输出所需信息。它也有物理边界。InnoDB 二级记录遇到删除标记或页上有过新的修改时，可能仍要查聚簇记录核实版本。锁定读也可能访问并锁定聚簇记录。别把执行计划上的 `Using index` 当作对所有情况下零聚簇访问的保证。[多版本与二级索引](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)

<!--lab:my-cover-->

假设有五棵二级索引，主键从 8 字节换成 36 字节，且每棵都需要完整携带它，一千万行仅叶条目新增约 `28×5×10000000=1400000000` 字节。还没有计算内部节点或额外空闲空间。反过来，若为了覆盖把商品描述也塞进每个索引，读一页能得到的条目变少，更新描述还要维护这些副本。

### 4.4 用字典序画出联合索引的边界

把 `ix_feed(user_id,created_at,id,status)` 抄成纸条。先比较用户，相同才比时间，再比编号，最后比状态。以下省略年月。

```text
7   01 09:00   101   PAID
7   02 10:00   102   NEW
7   03 08:00   104   CANCELLED
7   03 08:00   105   NEW
8   02 11:00   103   PAID
```

现在找用户 7 在 2 日到 3 日的待支付单：

```sql
SELECT id,created_at,status
FROM orders
WHERE user_id=7
  AND created_at >= '2026-05-02'
  AND created_at <  '2026-05-04'
  AND status='NEW'
ORDER BY created_at DESC,id DESC;
```

第一步锁定用户 7 的连续段。第二步在这段里定位第一个不早于 2 日的时间，止于 4 日下界之前。第三步逐条看状态。102、104、105 都在区间内，104 需要剔除。若反向扫描这段就得到 105、102。半开时间区间还能容纳 3 日最后一秒的小数部分，并能和下一天无重叠地拼接。

为什么不能在遇到 CANCELLED 就停？因为下一条更大编号下又可以出现 NEW。这里状态无法把整个搜索压缩为一段只含 NEW 的区间。它仍能参与过滤和覆盖。对 `(a,b,c)`，`a=7 AND b IN (2,3) AND c=5` 还可以拆成两个等值区间，每个都用到 c。把“范围之后全失效”换成一个问题：能否画出更窄的、有序且连续的一个或多个范围？[范围优化](https://dev.mysql.com/doc/refman/8.0/en/range-optimization.html)

| 条件与排序 | 在 ix_feed 上能利用什么 |
|---|---|
| 只给 user_id | 用户段，段内按时间与编号有序 |
| 只给 created_at | 各用户各有一段，普通单段定位缺少首列 |
| user_id 等值，id 等值 | 按用户缩小，且另有更直接的主键路径 |
| user_id 等值，按时间降序、编号升序 | 整段反向会同时反转两列，混合方向可能需另排 |
| 多个用户，按时间全局倒序 | 各段内有序，段与段之间先按用户排 |

缺少首列时仍可能扫描整个较窄索引。特定查询还能用跳跃扫描，枚举少量不同前缀后分别定位。区分“没法从一个连续区间直接定位”和“完全不能选这棵树”。

<!--lab:my-prefix-->

#### 两条集合相同的 SQL，起跑线可能不同

用户 7 要按时间正序继续导出，上一批结束于 3 日的 104。先把“下一条”的定义画在纸条上。从时间严格大于 3 日 08:00 的地方开始，五行样本会返回空。还缺同一时刻编号大于 104 的那一小段。两段互斥，而且都必须在用户 7 内。

```sql
SET @boundary=CAST('2026-05-03 08:00:00.000000' AS DATETIME(6));
SELECT id FROM orders
WHERE user_id=7 AND (created_at,id)>(@boundary,104)
ORDER BY created_at,id;

SELECT id FROM orders
WHERE user_id=7 AND (created_at>@boundary
                  OR (created_at=@boundary AND id>104))
ORDER BY created_at,id;
```

两句都应只得 105。元组比较从左到右，到第一个不同的位置就能裁决。这里两列都非空，展开式可直接验证。若允许时间缺失，就要先定义缺失行排在哪、游标怎样表达它，普通大于和等于遇 NULL 都可能得未知。此时照抄展开式仍会漏数据。

用最容易漏括号的一版来测越权。把边界改成 2 日 11:00，编号改成 100。正确查询给 104、105。下面特意省掉括号。

```sql
SELECT id,user_id FROM orders
WHERE user_id=7 AND created_at>'2026-05-02 11:00'
   OR created_at='2026-05-02 11:00' AND id>100
ORDER BY created_at,id;
```

AND 比 OR 结合得更紧，用户约束只在左支。右支捞到 (103,8)，排在另两条前面。使用用户 7 自己的时间戳做单元测试，恰好很难发现这个错误。构造一条别人的同刻记录，才真正覆盖了边界。[运算符优先级](https://dev.mysql.com/doc/refman/8.0/en/operator-precedence.html)

然后给前两条正确查询各加 `EXPLAIN FORMAT=JSON`，在 FROM 后用 `orders FORCE INDEX(ix_feed)` 固定候选树，再去掉提示重测。记录 access_type、used_key_parts、key_length、attached_condition。如果一条只按用户进入索引，再逐条算元组比较，另一条能把时间和编号合进范围起点，读到第一页的成本就不同。MySQL 8.0 手册专门给出[行构造器范围优化的例子](https://dev.mysql.com/doc/refman/8.0/en/row-constructor-optimization.html)。小表计划相同也不矛盾，下一步应把边界移到第 10 章八千行用户段的末端，比较实际迭代器。

#### 看似长了一列的索引

假如另一个工程师只建了 (user_id,created_at,status)，认为二级叶子会带主键，所以可以无条件省掉显式 id。把 104、105 放在一起看，恰好 CANCELLED 排在 NEW 前面，编号也递增，样本会误导我们。只用一个临时副本就能拆穿这个巧合。

```sql
CREATE TEMPORARY TABLE tie_lab (
  id BIGINT PRIMARY KEY,u BIGINT NOT NULL,t DATETIME(6) NOT NULL,
  st VARCHAR(12) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  KEY tail_key(u,t,st),KEY middle_key(u,t,id,st)
) ENGINE=InnoDB;
INSERT INTO tie_lab VALUES
 (1,7,@boundary,'NEW'),(2,7,@boundary,'CANCELLED'),(3,7,@boundary,'NEW');
SELECT id,st FROM tie_lab WHERE u=7 ORDER BY t,st,id;
SELECT id,st FROM tie_lab WHERE u=7 ORDER BY t,id;
EXPLAIN SELECT id,st FROM tie_lab FORCE INDEX(tail_key)
WHERE u=7 ORDER BY t,id;
EXPLAIN SELECT id,st FROM tie_lab FORCE INDEX(middle_key)
WHERE u=7 ORDER BY t,id;
DROP TEMPORARY TABLE tie_lab;
```

第一种顺序为 2、1、3，第二种为 1、2、3。尾部补的主键只在前面各列相同的条目间决定次序。表很小，先用结果证明两个顺序不同，再看计划是否需要 filesort。若再限定 `st='NEW'`，两个有资格的编号只剩 1、3，固定列不再造成交错。若删除 status 而只建 (u,t)，InnoDB 扩展的主键列又有机会直接接在 t 后。设计时分别写出索引实际顺序、等值固定列和要求的 ORDER BY，划掉常量后再比。[索引扩展](https://dev.mysql.com/doc/refman/8.0/en/index-extensions.html)与[索引排序条件](https://dev.mysql.com/doc/refman/8.0/en/order-by-optimization.html)

### 4.5 把三种节省分开量

把上面查询多取一列 `price_cent`。索引中没有它。若引擎把三个主键都拿去回表，再由上层丢掉 104，会白取一次整行。索引条件下推（ICP）允许引擎先在二级索引条目检查可下推的状态条件，通过才去取整行。

```mermaid
flowchart TD
    A[范围内三条] --> B{索引内看状态}
    B -->|不符| C[跳过104]
    B -->|符合| D{缺少列}
    D -->|是| E[回表取单价]
    D -->|否| F[返回索引列]
    E --> G[上层剩余过滤]
```

按常规路径做纸面计数，先忽略额外可见性检查：

| 设计 | 候选条目 | 为取缺失列回表 | 输出 |
|---|---:|---:|---:|
| 原索引，要单价，状态留上层 | 3 | 3 | 2 |
| 原索引，要单价，状态可下推 | 3 | 2 | 2 |
| 原索引，不要单价，覆盖 | 3 | 0 | 2 |
| 换成用户、状态、时间、编号，要单价 | 2 | 2 | 2 |

最后一行把两个等值条件放在时间之前。但“所有状态混排的最近订单”又会被状态切成几段。索引列顺序来自接口组合。只看单列选择性，无法做这个取舍。

```sql
SET @saved_switch=@@session.optimizer_switch;
SET SESSION optimizer_switch='index_condition_pushdown=on';
EXPLAIN SELECT id,price_cent FROM orders FORCE INDEX(ix_feed)
WHERE user_id=7 AND created_at>='2026-05-02'
  AND created_at<'2026-05-04' AND status='NEW';
SET SESSION optimizer_switch='index_condition_pushdown=off';
EXPLAIN SELECT id,price_cent FROM orders FORCE INDEX(ix_feed)
WHERE user_id=7 AND created_at>='2026-05-02'
  AND created_at<'2026-05-04' AND status='NEW';
SET SESSION optimizer_switch=@saved_switch;
```

只在独立会话改变开关。比较 key、type 和 Extra，寻找 `Using index condition` 的变化。强制索引用于隔离变量，打开开关只允许优化器使用它。InnoDB 的 [ICP](https://dev.mysql.com/doc/refman/8.0/en/index-condition-pushdown-optimization.html) 用于合适的二级索引访问，聚簇索引已经拿到了完整记录。两个 EXPLAIN 无法直接测得物理读次数。

<!--lab:my-icp-->

### 4.6 拆解“索引失效”的报案

```sql
EXPLAIN SELECT * FROM orders WHERE user_id=7
  AND YEAR(created_at)=2026;
EXPLAIN SELECT * FROM orders WHERE user_id=7
  AND created_at>='2026-01-01' AND created_at<'2027-01-01';
SELECT '01'=1 AS numeric_equal,'01'='1' AS text_equal;
```

第一条依旧可能利用用户前缀，但普通时间键通常不能直接按年份表达式定位。第二条显式写出时间边界。第三条结果依次为 1 和 0。手机号、请求号一类字符串拿数字比较，多个不同文本可能转为相同数字，原有文本排序无法提供同样的等值定位。Java 应按列类型绑定，不能只给参数加引号后就忽略前导零早已被解析掉的事实。

前缀 `LIKE 'ab%'` 在合适排序规则和索引下能界定起点，`LIKE '%ab'` 往往要逐项检查。`OR` 两侧都有合适索引时可能合并索引结果，一侧要扫全表时再走另一棵树可能只增加成本。把 OR 改成 UNION ALL 前，要检查同一行能否同时满足两支，重复行会改变金额。

**练习。** 客服每天按 SKU 查最近 20 笔订单。已有 `ix_sku`，能否稳定只看 20 个索引条目？给新索引之前要调查什么？

**解。** 现有二级键按 SKU 后接主键，主键与创建时间未承诺同序。热门 SKU 可能先取出许多行再排。候选 `(sku,created_at,id)` 在固定 SKU 下能反扫并提前停止，若还筛状态，仍可能跳过许多条。先看热门与冷门 SKU 的订单量、请求频率、实际排序行数、写入成本。新索引首列仍是 SKU，旧索引可能冗余，但外键依赖、其他查询和窄索引的优势都要验证。第 10 章再用有偏分布做比较。

#### 让翻页断在一微秒之间

原始五张单的时间都恰好落在整秒上。现在把列表放进可回滚的事务，模拟一条在页面加载之后才被看见的记录。这里用本事务自己的写入控制可见集合，下一章以后再换成两个提交时刻。只试排序，不写真实订单。

```sql
CREATE TEMPORARY TABLE page_lab (
  id BIGINT PRIMARY KEY,t DATETIME(6) NOT NULL,KEY ix_t(t,id)
) ENGINE=InnoDB;
INSERT INTO page_lab SELECT id,created_at FROM orders WHERE user_id=7;
START TRANSACTION;
INSERT INTO page_lab VALUES (201,'2026-05-03 08:00:00.000003'),
                            (202,'2026-05-03 08:00:00.000004');
SELECT id,t FROM page_lab ORDER BY t DESC,id DESC LIMIT 2;
SELECT t,id INTO @last_t,@last_id FROM page_lab
ORDER BY t DESC,id DESC LIMIT 1,1;
INSERT INTO page_lab VALUES (203,'2026-05-03 08:00:00.000005');
SELECT id FROM page_lab ORDER BY t DESC,id DESC LIMIT 2,2;
SELECT id FROM page_lab WHERE t<@last_t OR (t=@last_t AND id<@last_id)
ORDER BY t DESC,id DESC LIMIT 2;
ROLLBACK;
SELECT COUNT(*) FROM page_lab;
DROP TEMPORARY TABLE page_lab;
```

读一遍游标变化。第一屏是 202、201，末尾 201 的小数是 000003。加入 203 后，整段变成 203、202、201、105、104、102、101。按偏移跳两个，得到 201、105，201 重复了。精确边界给出 105、104。回滚撤销三个插入，留下四条。若将时间砍到整秒，这一轮同秒编号碰巧都比 201 小，结果仍可能对。重新建表，把插入语句里的编号 201 改为 99 再试，时间顺序不变，截断后同秒的 105 和 104 却都不小于 99，错误边界会直接落到 102、101。可以在回滚前用下面的语句模拟客户端丢失精度。

```sql
-- 在第一段的 ROLLBACK 之前插入本段
SET @cut=DATE_FORMAT(@last_t,'%Y-%m-%d %H:%i:%s');
SELECT id FROM page_lab WHERE t<@cut OR (t=@cut AND id<@last_id)
ORDER BY t DESC,id DESC LIMIT 2;
```

这个反例也说明测试数据应当包含编号比旧订单小的新订单。若所有测试记录都按编号逐秒创建，哪怕把整个时间比较删掉都可能通过。真实接口还要固定时区约定，把完整时间和 BIGINT 无损往返一次，再把反序列化的参数交给 SQL。[小数秒精度](https://dev.mysql.com/doc/refman/8.0/en/fractional-seconds.html)

游标解决了插在边界之前的记录挤动页码的问题。若导出期间有人把已输出的 202 的时间改到 2 日，它会在以后再次满足条件。若把尚未输出的 102 改到 4 日，又会永远落在边界之前。索引仍然有序，每一次查也都正确。要保证整份文件只包含某一时点的事实，必须把“哪一版数据”也写进需求。

## 5. 事务与 ACID

### 5.1 把转账题搬到仓库

经典转账题里，甲扣 100，乙加 100。若第一句自动提交，第二句找不到乙，钱就从账上消失。即使把两句都放进事务，第二句影响零行也可以是一次成功执行的 SQL。只有程序判断乙确实收到了钱，数据库才知道这次业务是否应该提交。

在本店，可售库存相当于甲，订单占用相当于乙。先试一笔完整的预演。两个写语句之间和提交前都可以运行第 2 章对账查询。

```sql
START TRANSACTION;
UPDATE stock
SET available=available-2,ver=ver+1
WHERE sku=10 AND available>=2;
SELECT ROW_COUNT() AS deducted;
INSERT INTO orders
 (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (106,7,'e',10,2,19900,'NEW','2026-05-04 10:00');
SELECT available,ver FROM stock WHERE sku=10;
SELECT id,qty FROM orders WHERE user_id=7 AND request_id='e';
ROLLBACK;
SELECT available,ver FROM stock WHERE sku=10;
SELECT COUNT(*) FROM orders WHERE id=106;
```

扣减命中 1 行。刚扣完时本事务对账差额为 2，插入后恢复为 0。回滚前自己看到 0 件、版本 1 和新订单。回滚后恢复为 2 件、版本 0，新单计数 0。这里最后选择回滚是为了复用样本，真实成功路径执行 COMMIT。`ROW_COUNT()` 要紧跟目标语句，Java 可直接读取 `executeUpdate()` 的返回值。

再把数量换成 3。不要执行后续插入：

```sql
START TRANSACTION;
UPDATE stock SET available=available-3,ver=ver+1
WHERE sku=10 AND available>=3;
SELECT ROW_COUNT() AS deducted;
ROLLBACK;
```

返回 0。可能商品不存在，也可能库存不够。业务可以统一返回“不可购买”，需要细分原因时再查并留意两句之间的状态变化。输入要先验证是正整数，否则扣负数等价于加库存，扣零还可能只改版本。查价也要来自可信的定价结果。

<!--lab:my-transfer-->

### 5.2 ACID 各自回答什么

| 性质 | 在订单中的具体检验 | 背后需要的机制 |
|---|---|---|
| 原子性 A | 两步执行到一半放弃，能否撤销 | undo、事务回滚与错误处理 |
| 一致性 C | 每次合法提交后数量是否守恒 | 约束、正确业务规则和并发控制 |
| 隔离性 I | 另一请求能看到或改到哪一步 | 版本选择、锁、隔离级别 |
| 持久性 D | 收到成功后主机重启是否还在 | redo 与提交刷盘策略、可靠存储 |

如果把扣 2 写成扣 1，却插入数量 2，两个语句可以完全原子地一起成功。库存仍非负、外键合法，跨表差额却成了 -1。一致性必须先由业务定义，再把能表达的部分交给数据库约束，其余通过更新协议、并发测试和对账保证。

### 5.3 让数据库在写入那一刻检查余量

两个请求都先读到 2，各要 2。若 Java 各自算好 `newAvailable=0`，随后都执行 `SET available=0` 并各插一张订单，最终账面仍然非负，却多卖两件。行锁可以使两个写入依次执行，无法修复第二个请求早就算错的常量。

把条件和减法写进同一 UPDATE。第一个事务改到 0 后持锁，第二个修改同一行需要等待。若第一个提交，第二个拿到当前记录时余量为 0，不再满足条件。若第一个回滚，第二个可以从 2 扣到 0。这种方式适合“只要现在够卖就接受”。

另一种需求是运营人员打开后台看见版本 0，修改时必须保证从打开页面起没有别人动过该记录：

```sql
START TRANSACTION;
UPDATE stock SET available=available-1,ver=ver+1
WHERE sku=10 AND ver=0 AND available>=1;
SELECT ROW_COUNT();
UPDATE stock SET available=available-1,ver=ver+1
WHERE sku=10 AND ver=0 AND available>=1;
SELECT ROW_COUNT();
ROLLBACK;
```

第一次 1，第二次 0，即使还剩一件也会拒绝过期编辑。这就是乐观并发控制。所有相关写路径都要推进版本，冲突时重读并重新计算。`ver` 是业务列，第 7 章的内部事务 ID 是另一套机制。若计算必须读多列、决策很短，也可以先 `SELECT ... FOR UPDATE` 再修改。不要拿着数据库锁等待运营人员点击确认。

<!--lab:my-stock-->

### 5.4 最危险的分支是“只失败了一句”

在交互客户端逐句执行下面的故意冲突。确保报错后还在原连接。若工具遇错自动中断，手动执行回滚。

```sql
START TRANSACTION;
UPDATE stock SET available=available-1,ver=ver+1
WHERE sku=10 AND available>=1;
INSERT INTO orders
 (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (106,7,'d',10,1,19900,'NEW','2026-05-04 11:00');
-- 预期 uq_request 冲突，错误 1062
SELECT available FROM stock WHERE sku=10;
ROLLBACK;
SELECT available FROM stock WHERE sku=10;
```

用户 7 的 d 早已有 105。普通重复键错误通常只撤销失败语句，前面的扣减还在，自己先看到 1，回滚后才是 2。如果捕获异常后顺手提交，就会发生“重试没生成新单，但又少一件”。参看 [InnoDB 错误处理](https://dev.mysql.com/doc/refman/8.0/en/innodb-error-handling.html)。

实际接口可以先插订单争取请求键，再条件扣库存，两步同一事务。重复请求会在唯一性检查处等待前一笔裁决。先插也有成本，外键检查会在父记录上取共享锁，多请求随后升级库存锁可能形成死锁。本课统一先改库存再写订单，重复请求可能碰到库存已空而提前失败，所以**零行分支也要回查原请求**。

```mermaid
flowchart TD
    A[校验请求] --> B[条件扣减]
    B -->|一行| C[写订单]
    B -->|零行| R[回滚]
    C -->|请求冲突| R
    C -->|成功| D[提交]
    R --> E[主库新事务查请求]
    D -->|回执丢失| E
    D -->|已确认| F[返回订单]
    E --> G{匹配原请求}
    G -->|是| F
    G -->|参数不同| H[拒绝复用]
    G -->|未找到| I[按失败原因处理]
```

查到已有单时核对 SKU、数量和约定的价格凭据等，参数不同要报冲突。订单号主键冲突也可能触发 1062，不能一见错误码就把别人的订单当成功返回。提交期间连接断开时，服务器可能已经提交，也可能仍在处理。一次查空不足以证明失败，用相同请求键做有界重试或返回处理中。若已明确是库存不足且没有历史请求，就返回缺货。此设计只固化已接受的订单，若连失败答复也要求完全相同，要另存请求处理结果。

#### 一次结算买两种商品，第二种要不到怎么办

一张购物车含键盘两把、鼠标四只。店里只剩三只鼠标。仍沿用一张订单只含一个 SKU 的约定，购物车成功时应生成两张单。先约定必须全买到，否则一张都不要。把这句话写成提交前的检查表，每个商品要有一次扣减和一张等量订单。只要有一对不全就不能交付。可以用这个失败用例看清保存点能恢复到什么位置。

```sql
START TRANSACTION;
SAVEPOINT empty_cart;
UPDATE stock SET available=available-2,ver=ver+1
WHERE sku=10 AND available>=2;
SELECT ROW_COUNT() AS first_ok;
INSERT INTO orders(id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (301,9,'cart-k',10,2,19900,'NEW','2026-05-04 09:00');
SAVEPOINT after_keyboard;
UPDATE stock SET available=available-4,ver=ver+1
WHERE sku=20 AND available>=4;
SELECT ROW_COUNT() AS second_ok;
ROLLBACK TO SAVEPOINT after_keyboard;
SELECT sku,available,ver FROM stock WHERE sku IN (10,20) ORDER BY sku;
SELECT id FROM orders WHERE user_id=9;
ROLLBACK TO SAVEPOINT empty_cart;
SELECT sku,available,ver FROM stock WHERE sku IN (10,20) ORDER BY sku;
SELECT id FROM orders WHERE user_id=9;
ROLLBACK;
```

first_ok 为 1，second_ok 为 0。第一次退到保存点，读到 (10,0,1)、(20,3,0) 和 301。这时第 2 章的数量对账完全能通过。键盘占用已经从 4 增至 6，301 正好解释两把的去处。但客户选择的是整车购买，这个状态若提交仍然违约。第二次退到开头，读到 (10,2,0)、(20,3,0)，301 消失。保存点名对应同一事务里的一个撤销位置。它没有独立的提交能力，也不能让另一个会话提前看见 301。

再做一轮，把鼠标需求改成三只，两处数字都要改。第二步此时命中 1 行。在回到 after_keyboard 之前插入下句，随后复用原有观察和回滚步骤。

```sql
INSERT INTO orders(id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (302,9,'cart-m',20,3,4900,'NEW','2026-05-04 09:00');
```

在两张单都存在的时刻，两种可售都是 0，总价 `2×19900+3×4900=54500` 分。回到 after_keyboard，302 和鼠标扣减一起撤去。若业务允许部分成交，此处可以为用户明确列出接受了哪一项、拒绝了哪一项。若业务不允许，应用直接完整回滚通常更清晰。另一个细节是回到保存点后，InnoDB 对已有记录取得并保存在内存中的一些行锁仍保留。不要在这里等顾客确认替代品。最后的完整 ROLLBACK 才结束实验事务。[保存点与锁的释放范围](https://dev.mysql.com/doc/refman/8.0/en/savepoint.html)

把这次实验变成接口测试还要多走一步。假设用户刷新购物车后调整了鼠标数量，前端依然发送同一个 cart-k，后端却为鼠标重新发号。分行唯一只能告诉你键盘项曾经处理过，不能还原客户当时同意的整组商品。若外部契约以整车为单位，应给整车独立的请求键，保存规范化明细和处理结果。明细先按 SKU 合并、按稳定顺序排列，再比较数量、报价和币种。整车记录、子单和扣减在同一事务提交。允许部分成功时还需让重放返回原先选中的子集。到底在哪一层去重，取决于用户能独立重发哪一种操作。

### 5.5 取消与支付抢同一张单

```sql
START TRANSACTION;
SELECT sku,qty,status FROM orders WHERE id=105 FOR UPDATE;
UPDATE orders SET status='CANCELLED'
WHERE id=105 AND status='NEW';
SELECT ROW_COUNT() AS won;
-- 仅当 won 为 1，使用锁定读得到的 sku 和 qty
UPDATE stock SET available=available+1,ver=ver+1 WHERE sku=10;
SELECT available FROM stock WHERE sku=10;
UPDATE orders SET status='CANCELLED'
WHERE id=105 AND status='NEW';
SELECT ROW_COUNT() AS again;
ROLLBACK;
```

第一次状态迁移成功，库存临时变成 3。第二次命中零行，不得再加。支付路径用 `UPDATE orders SET status='PAID',paid_at=UTC_TIMESTAMP(6) WHERE id=105 AND status='NEW'`，输掉状态竞争的回调需要按实际支付结果处理退款或人工核对。外部扣款不会跟 MySQL 一起回滚。这里取消先锁单再找库存，和其他业务组合时应审查锁顺序，特别是重试同一请求的路径。

**练习。** Java 方法里第一句通过连接池的便捷方法更新库存，第二句才调用 `setAutoCommit(false)`，最后抛异常。会发生什么？消息该何时发？

**解。** 若第一句在自动提交下完成，后面的事务边界已经晚了。先取同一连接，关闭自动提交，所有 DAO 共享它，检查每条写入的返回值，正常提交，异常回滚，提交回执不明则查请求键。归还连接前清理事务和会话状态，连接已损坏应丢弃。提交前发消息可能发出一张最终回滚的订单，提交后直接发又有崩溃窗口。可把待发送事件和订单同事务写入事件表，后台重发，消费端用唯一事件号去重。第 11 章把它扩展到跨库库存。

#### 两条终态更新相遇时，输家能读到什么

在 A、B 各确认 105 仍为 NEW、paid_at 为空，键盘库存为 2。下面第一轮让付款线程反悔，第二轮才提交。B 不要一次执行到最后，等待期间需要 A 先作决定。

```sql
-- A1
START TRANSACTION;
UPDATE orders SET status='PAID',paid_at='2026-05-03 08:10'
WHERE id=105 AND status='NEW';
SELECT ROW_COUNT();
-- B1
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT status,paid_at FROM orders WHERE id=105;
UPDATE orders SET status='CANCELLED' WHERE id=105 AND status='NEW';
```

A 命中 1。B 的普通读能从已提交历史得到 NEW，所以会发起取消。它的 UPDATE 要修改当前记录，此处等待。A 执行 `ROLLBACK;`。B 的语句返回后立即执行以下操作。

```sql
SELECT ROW_COUNT() AS cancelled;
UPDATE stock SET available=available+1,ver=ver+1 WHERE sku=10;
SELECT o.status,o.paid_at,s.available
FROM orders o JOIN stock s ON s.sku=o.sku WHERE o.id=105;
ROLLBACK;
```

这段加库存只在 cancelled 确认为 1 且已知 105 是一把键盘时执行。应读到 CANCELLED、NULL、3。B 回滚后，两个动作都消失。现在原样重做 A1、B1，唯一改变是在 B 等待时 A 执行 `COMMIT;`。这一轮 B 只执行下面四句。

```sql
SELECT ROW_COUNT() AS cancelled;
SELECT status,paid_at FROM orders WHERE id=105;
SELECT status,paid_at FROM orders WHERE id=105 FOR UPDATE;
ROLLBACK;
```

预期依次为 0、NEW 与 NULL、PAID 与 08:10 的支付时间。第二轮取消条件对当前记录已经为假，B 没写出自己的新版本，普通读依然沿用第一次读的截面。若看见旧 NEW 就在 Java 里判定“刚才数据库一定没执行”，继续重复取消，只会错过这一条有用的零行证据。先结束事务再读最新事实。

最后由 A 在独占教学库复原。本句模拟重新装载样本，不是支付退款操作。只在确认刚才提交了指定时间的实验付款且无人再写时执行。

```sql
UPDATE orders SET status='NEW',paid_at=NULL
WHERE id=105 AND status='PAID' AND paid_at='2026-05-03 08:10';
SELECT ROW_COUNT();
SELECT available,ver FROM stock WHERE sku=10;
```

预期 1 和 (2,0)。如果把支付语句拆成先写 PAID、后填 paid_at，第一句本身就违反 CHECK，事务还没走到第二句便失败。事务把多句修改一起提交，不能要求每条语句的行约束一直延迟到提交再检查。[CHECK 的检查时机](https://dev.mysql.com/doc/refman/8.0/en/create-table-check-constraints.html)与[一致性读遇到其他事务的修改](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html)

### 5.6 用 JDBC 走一遍异常路径

下面的独立程序只操作实验库的用户 7、商品 10、订单 106。把关键参数缩减到请求号、数量和是否真正提交，方便对照前面的 SQL。为看清物理连接的生命周期，这里每次新建连接，关闭后由进程退出。约定 JDBC_URL 指向可丢弃的 forge_shop 主库，JDBC_USER、JDBC_PASSWORD 由本地实验环境提供。运行时把已有的 MySQL Connector/J 驱动放入类路径。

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
                        "UPDATE stock SET available=available-?,ver=ver+1 " +
                        "WHERE sku=10 AND available>=?")) {
                    s.setInt(1, qty);
                    s.setInt(2, qty);
                    if (s.executeUpdate() != 1) {
                        c.rollback();
                        return "NO_STOCK";
                    }
                }
                try (PreparedStatement s = c.prepareStatement(
                        "INSERT INTO orders " +
                        "(id,user_id,request_id,sku,qty,price_cent,status,created_at) " +
                        "VALUES (106,7,?,10,?,19900,'NEW',UTC_TIMESTAMP(6))")) {
                    s.setString(1, key);
                    s.setInt(2, qty);
                    if (s.executeUpdate() != 1) throw new SQLException("insert");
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
                    System.err.println("commit: " + ex.getSQLState());
                    return "UNKNOWN";
                }
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                    throw ex;
                }
                if (ex.getErrorCode() == 1062) return "DUPLICATE";
                throw ex;
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        String key = args.length > 0 ? args[0] : "e";
        int qty = args.length > 1 ? Integer.parseInt(args[1]) : 2;
        if (qty <= 0 || !key.matches("[a-zA-Z0-9-]{1,40}"))
            throw new IllegalArgumentException();
        String result = attempt(key, qty, args.length == 3 && "commit".equals(args[2]));
        System.out.println(result);
        if (result.equals("DRY_RUN") || result.equals("COMMITTED")) return;
        try (Connection c = open(); PreparedStatement s = c.prepareStatement(
                "SELECT id,sku,qty,price_cent,status FROM orders " +
                "WHERE user_id=7 AND request_id=?")) {
            s.setString(1, key);
            try (ResultSet r = s.executeQuery()) {
                if (!r.next()) {
                    System.out.println("NO_MATCH: " + result);
                } else if (r.getInt("sku") != 10 || r.getInt("qty") != qty
                        || r.getInt("price_cent") != 19900) {
                    System.out.println("KEY_CONFLICT");
                } else {
                    System.out.println(r.getLong("id") + " " + r.getString("status"));
                }
            }
        }
    }
}
```

保存为 BuyOnce.java，以 Windows 为例，让环境变量 MYSQL_JAR 指向驱动 jar 的完整路径。下面三次运行都不保留写入。

```powershell
javac -encoding UTF-8 BuyOnce.java
java -cp ".;$env:MYSQL_JAR" BuyOnce
java -cp ".;$env:MYSQL_JAR" BuyOnce d 1
java -cp ".;$env:MYSQL_JAR" BuyOnce d 2
```

第一次默认 e、两件，看到 DRY_RUN。第二次命中已有 d，输出 DUPLICATE 和 105 NEW。第三次同一请求号却要两件，返回 KEY_CONFLICT。重新查库存仍为 2。注意第三次也能先扣成 0，靠异常路径回滚恢复。若把最后两个参数换成 e 3，扣减本身未命中，会看到 NO_STOCK 和 NO_MATCH。

只有追加第三个参数 commit 才尝试真实提交。例如 e 2 commit 首次成功后，同样参数再执行一次，会先看到 NO_STOCK，再查到 106 NEW。随后按第 6 章清理脚本复位。程序为复现同一候选单固定了 106，不能用来接收多个独立新请求。UNKNOWN 后的 NO_MATCH 要保留待核查状态，DUPLICATE 后的 NO_MATCH 则要排查其他唯一键冲突。连接关闭、查证本身也可能失败，调用方应把异常关联到原请求号，不能自动换号重发。

#### 给 Java 异常路径装一个可预测的故障

先不用拔网线。测试连接在第一条 UPDATE 成功、第二条 INSERT 尚未执行时主动抛异常，能隔离出应用自身的事务边界问题。复制上面的 Java 程序到独立练习目录，在准备 INSERT 之前临时加入下面的分支，重新编译。不要放在设置 committing 之后。

```java
if (Boolean.getBoolean("lab.failAfterStock")) {
    throw new SQLException("after stock", "45000", 1644);
}
```

```powershell
javac -encoding UTF-8 BuyOnce.java
java -D"lab.failAfterStock=true" -cp ".;$env:MYSQL_JAR" BuyOnce e 2
```

预期进程因 SQLException 异常退出，堆栈含 after stock。程序没有把任意异常翻译成缺货。用另一个自动提交连接执行下句，应为 (2,0,0)。若只核对订单不存在，会漏过第一步已被错误地自动提交的实现。

```sql
SELECT available,ver,
       (SELECT COUNT(*) FROM orders WHERE user_id=7 AND request_id='e') AS accepted
FROM stock WHERE sku=10;
```

再把故障点移到插入成功后、判断 dry run 前。仍用同一命令。此时先在程序中打断点，若本连接查询能看到 106，另一连接的普通 RC 查询仍得 (2,0,0)，继续后两边都应回到基线。两次都不应有任何发货调用。最后删掉故障分支重编，确认正常演练仍返回 DRY_RUN。这里检验的是提交前明确抛错的路径。提交调用已经发出时，不能从类似的异常堆栈推断服务器没有执行。

代码评审还有一个陷阱。有人在 finally 一律调用 `c.setAutoCommit(true)` 以“恢复现场”。若连接上仍有活动事务，改变自动提交模式可能直接提交它。先确认 commit 或 rollback 的结果，失败则按连接池的失效连接机制隔离物理连接，把清理异常附在原异常后。对照 [JDBC Connection 的 setAutoCommit、rollback 与 close 契约](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html)，特别检查 try 块带返回值时资源关闭仍可能抛异常。一次业务结果和一次连接归还结果应分别记录。

## 6. 并发问题与隔离级别

### 6.1 给读操作加上时间坐标

同一张商品详情页上，库存数字从 2 变成 1 可能是正确刷新。对一份需要同一时点的对账报表，前半张用昨天的库存，后半张用今天的订单就会误报。选择隔离级别要从“哪些观察必须属于同一个时点”开始。

| 现象 | 固定什么再观察 | 干扰事务做了什么 |
|---|---|---|
| 脏读 | 一个后来被撤销的值 | 写过但尚未提交 |
| 不可重复读 | 同一行的属性 | 两次读之间提交更新 |
| 幻读 | 同一条件命中的成员集合 | 插入、删除或改变成员资格 |
| 丢失更新 | 两次修改应有的合成结果 | 使用旧值计算后覆盖 |
| 写偏差 | 跨多行的业务约束 | 读同一组事实，各改不同行 |

成员变动不一定改变总数。删除一张、插入另一张，COUNT 相同，明细已经不同。做实验要打印主键。下面是同一事务中普通 SELECT 的实用对照，写入和锁定读另讲。

| InnoDB 级别 | 其他事务未提交值 | 后续普通读 | 代价或限制 |
|---|---|---|---|
| READ UNCOMMITTED，RU | 可能读到 | 很难得到稳定视图 | 不适合订单事实判断 |
| READ COMMITTED，RC | 不读 | 每次一致性读取新快照 | 连续报表可能跨时点 |
| REPEATABLE READ，RR | 不读 | 复用事务的一致性快照 | 读历史与改当前可能不同 |
| SERIALIZABLE | 不读 | 显式事务内普通查询通常转共享锁定读 | 更多等待与锁升级冲突 |

标准对 RR 的最低要求与 InnoDB 的实际实现要分开说。InnoDB 默认 RR，实例可调整。在 SERIALIZABLE 下还要区分自动提交的独立只读语句与多语句事务。[官方隔离级别说明](https://dev.mysql.com/doc/refman/8.0/en/innodb-transaction-isolation-levels.html)

### 6.2 第一轮，让一个读数消失

A、B 均已选中 forge_shop。A 先执行：

```sql
START TRANSACTION;
UPDATE stock SET available=0 WHERE sku=10;
```

B 在 A 尚未结束时执行：

```sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
START TRANSACTION;
SELECT available FROM stock WHERE sku=10;
```

通常读到 0。现在 A 执行 `ROLLBACK;`，B 再执行同一 SELECT，然后 `ROLLBACK;`。第二次为 2。若 B 在第一次读后通知顾客“售罄”，这条通知依据的是一笔从未成立的修改。把 B 换成 RC 重做，第一次也应看到 2，普通一致性读能沿历史找到它。若 B 换成 `FOR UPDATE`，它需要争夺当前行，通常会等 A 结束。

`SET TRANSACTION` 不加 SESSION 时只设置下一笔事务。务必紧接 START TRANSACTION，中间不要让工具插入别的访问表的语句。用 `SET SESSION TRANSACTION ...` 则影响连接后续事务，连接池中要避免设置泄漏。

<!--lab:my-isolation-->

### 6.3 第二轮，同时观察值和集合

这一轮 B 会提交，专用样本 106 在每轮后清理。先确认键盘剩 2、ver 为 0，106 不存在。A1：

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;
SELECT available FROM stock WHERE sku=10;
SELECT id FROM orders WHERE user_id=7 AND status='NEW' ORDER BY id;
```

B1：

```sql
START TRANSACTION;
UPDATE stock SET available=available-1,ver=ver+1
WHERE sku=10 AND available>=1;
INSERT INTO orders
 (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES (106,7,'e',10,1,19900,'NEW','2026-05-04 10:00');
COMMIT;
```

A2：

```sql
SELECT available FROM stock WHERE sku=10;
SELECT id FROM orders WHERE user_id=7 AND status='NEW' ORDER BY id;
SELECT available FROM stock WHERE sku=10 FOR UPDATE;
SELECT id FROM orders WHERE id=106 FOR UPDATE;
ROLLBACK;
```

B 清理，仅用于本章独占的基线数据：

```sql
START TRANSACTION;
DELETE FROM orders WHERE id=106 AND user_id=7 AND request_id='e';
UPDATE stock SET available=2,ver=0 WHERE sku=10;
COMMIT;
```

将 A1 中的隔离级别改成 `REPEATABLE READ`，完整重做 A1、B1、A2、清理。逐句预测如下。

| A 的观察 | RC | RR |
|---|---|---|
| A1 库存与订单 | 2，102 和 105 | 2，102 和 105 |
| A2 两条普通读 | 1，102、105、106 | 2，102 和 105 |
| A2 锁定库存 | 1 | 1 |
| A2 锁定新单 | 106 | 106 |

```mermaid
sequenceDiagram
    participant A as A处于RR
    participant B as B下单
    A->>A: 普通读建立视图
    B->>B: 扣减并写106
    B->>B: 提交
    A->>A: 普通读仍无106
    A->>A: 锁定读找到106
    A->>A: 回滚释放锁
```

RC 普通读第一次和第二次之间出现不可重复读和集合变化。RR 的相同快照读没看到后来插入的 106，但没有阻挡 B 插入。A2 换成锁定读就能取到它。若 A1 一开始就用范围锁定读，B1 可能停在等待中，这要结合第 8 章的访问路径分析。把“第二次看不见”和“别人插不进来”区分开，是解释幻读的关键。

<!--lab:my-phantom-->

#### 只交错一次提交，制造一张数据库里从未存在的报表

上一轮同时打印了明细和库存。现在把程序简化成一个很像 Java 服务的过程。第一个 DAO 求键盘被占几件，第二个 DAO 查可售，Java 把两个返回的整数相加。使用同一个连接是否足够？实验仍用 4.3 的 B1 和独占清理脚本，先确认已经清理上一轮。A 的局部变量故意在两条 SQL 之间保存旧值。

```sql
-- A1
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;
SELECT COALESCE(SUM(qty),0) INTO @used
FROM orders WHERE sku=10 AND status IN ('NEW','PAID');
SELECT @used;
```

读到 4。在 B 完整执行 4.3 的 B1 并确认 106 已提交。回 A 做第二次读取和一次独立复查。

```sql
-- A2
SELECT available,initial_qty INTO @left_now,@initial FROM stock WHERE sku=10;
SELECT @initial,@used,@left_now,@initial-@used-@left_now AS apparent_loss;
SELECT s.initial_qty,s.available,
       (SELECT SUM(o.qty) FROM orders o
        WHERE o.sku=s.sku AND o.status IN ('NEW','PAID')) AS used_now
FROM stock s WHERE s.sku=10;
ROLLBACK;
```

第一份输出为 (6,4,1,1)，像是少了一件。第二份为 (6,1,5)，核算正好。两条 DAO 分别读到了有效提交，从来没读到半笔事务。问题是 @used 存储了过去的值，即使后续数据库已经刷新了视图，它也不会重新求和。把两个 DAO 顺序交换再推一遍，旧可售 2 加新占用 5 得 7，差额变成负一，连误报方向都反了。

让 B 清理。A 把隔离级别换成 REPEATABLE READ，从 A1 重来，B1 仍在两次读之间提交。预期 A 的第一份输出变成 (6,4,2,0)，第二份为 (6,2,4)。若这次仍看到差额，先让每个 DAO 在同一条取数语句中附带 CONNECTION_ID() 和服务器 UUID，检查是否偷偷换了连接，或者框架在两次调用之间结束了事务。A 回滚后 B 再清理。读者可以把四种时序压缩为下表，逐格写下每一项究竟来自哪个提交点。

| 占用来自 | 可售来自 | 检查式 | 含义 |
|---|---|---|---|
| B 前 | B 前 | 6−4−2=0 | 旧快照完整 |
| B 后 | B 后 | 6−5−1=0 | 新快照完整 |
| B 前 | B 后 | 6−4−1=1 | 假缺货 |
| B 后 | B 前 | 6−5−2=−1 | 假超卖 |

#### 隔离级别继续升高，哪一步会先停下来

还有一种修法是在显式事务里把普通读升级为共享锁定读。要先看它改变了谁的等待时间。为了不在订单范围上引入额外锁，本次只读一个库存主键。先将 A 的下一笔事务设为 SERIALIZABLE，B 的等待用 A 尽快回滚来结束。

```sql
-- A
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
START TRANSACTION;
SELECT available FROM stock WHERE sku=10;
-- B
START TRANSACTION;
UPDATE stock SET available=available-1 WHERE sku=10 AND available>=1;
-- B 尚未返回，切到 A
SELECT available FROM stock WHERE sku=10;
ROLLBACK;
-- B 返回后
SELECT ROW_COUNT();
SELECT available FROM stock WHERE sku=10;
ROLLBACK;
```

A 两次都读到 2。B 在 A 回滚后修改 1 行，自己读到 1，最后回滚。若 A 只是自动提交下的一次独立 SELECT，当它返回时这次读事务已经结束，无法保护后面的人工作业。再把 A 换成显式 RR 并复做，B 通常不必等就能写出未提交的 1，A 的两次普通读仍都是 2。要区别这两轮，单看 A 的输出毫无用处，需要记 B 的 UPDATE 在 A 结束之前还是之后返回。

这也给出了选型依据。对账要求的是所读数据来自同一截面，若一条普通查询已经能表达，通常无需让所有扣库存的写者等报表结束。若下一步动作依赖这条记录在本事务中保持不变，才考虑明确锁定，且应把持锁时间控制在必要范围。参阅 [InnoDB 各隔离级别的普通读与锁定读](https://dev.mysql.com/doc/refman/8.0/en/innodb-transaction-isolation-levels.html)及[显式事务边界](https://dev.mysql.com/doc/refman/8.0/en/commit.html)。

### 6.4 第三轮，事务开始得早就一定看得早吗

再做 RR 那一轮，把 A1 的两条 SELECT 推迟到 B1 提交之后。只执行 `START TRANSACTION` 就切到 B。此时 A 第一次普通读通常得到 1 和三张待支付单。接下来清理并把 A 的开头换成：

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION WITH CONSISTENT SNAPSHOT;
```

仍然等 B1 提交才做普通读，这次应回到 2 和两张待支付单。显式请求在启动时建立一致性快照，适用于这里的 RR。单纯 `SELECT 1` 不访问 InnoDB 表，不能当作已经建立该读视图的证据。每一轮 A 结束后记得做 B 清理。[一致性非锁定读](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html)

#### 让丢失更新发生一次，再只换一行 SQL

原库存带订单约束，故意破坏它会影响后续章节。本轮用永久练习表，只要两边同库就能共享。A 在没有活动事务时创建，若已存在，先查明是否上次练习遗留，勿覆盖。

```sql
CREATE TABLE counter_lab (
  sku INT PRIMARY KEY, n INT NOT NULL, rev INT NOT NULL,
  CHECK(n>=0)
) ENGINE=InnoDB;
INSERT INTO counter_lab VALUES (10,2,0);
```

两个人各拿一把。若两次都成功，应该从 2 变 0。先让两边分别运行完全相同的读数程序，各自的 @seen_n 是各自会话保存的变量。

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT n,rev INTO @seen_n,@seen_rev FROM counter_lab WHERE sku=10;
SELECT @seen_n,@seen_rev;
```

两边都必须读到 (2,0) 才继续。接下来 A 执行一次下面的 UPDATE，B 也执行一次。B 停下后 A 提交，B 返回后也提交。

```sql
UPDATE counter_lab SET n=@seen_n-1,rev=rev+1 WHERE sku=10;
```

```text
             A 的局部变量     B 的局部变量     当前记录 (n,rev)
两次读完          2                2             (2,0)
A 写完            2                2             (1,1) 未提交
B 等待            2                2             (1,1) A 持锁
A 提交后 B 算     2                2             (1,2) B 持锁
B 提交后          2                2             (1,2)
```

任一窗口在事务外 `SELECT * FROM counter_lab;`，应见 (10,1,2)。rev 增了两次，说明第二次写确实执行了。B 的右侧第一项是保存在自己会话里的 2 减 1，第二项却是当前行里的 1 加 1。同一句更新里就有两种新鲜程度。只看排他锁确实让写串行，无法证明两个减法都生效。

每轮结束后 A 用 `UPDATE counter_lab SET n=2,rev=0 WHERE sku=10;` 自动提交复位。重做两边同读、A 写、B 等、A 提交、B 提交的时序，每轮只取下列一种写法。B 在提交前立刻读 ROW_COUNT()。

```sql
-- 第二轮
UPDATE counter_lab SET n=n-1,rev=rev+1 WHERE sku=10 AND n>=1;
-- 第三轮
UPDATE counter_lab SET n=@seen_n-1,rev=rev+1
WHERE sku=10 AND rev=@seen_rev AND n>=1;
```

| 写法 | B 拿到锁后计算什么 | B 命中 | 最终 (n,rev) |
|---|---|---:|---|
| 旧常量 | 2 减 1 | 1 | (1,2) |
| 当前行 | 1 减 1 | 1 | (0,2) |
| 带版本 | 当前版本 1 与期望 0 不同 | 0 | (1,1) |

第三轮剩一件并不意味着丢失更新，B 明确失败了，不能向第二个人答复已领取。若要继续，B 另开事务重新读取 (1,1)，按新条件决定能否再拿，若允许就重新计算并提交，才会到 (0,2)。改用 RC 重做第一轮，只要两边仍在 A 写前读完，保存在客户端的旧值不会自动刷新。判断某种隔离级别能否修复异常，必须指出它改变了时序中的哪条依赖。[UPDATE 对列当前值的使用](https://dev.mysql.com/doc/refman/8.0/en/update.html)

两边结束事务后由 A 执行 `DROP TABLE counter_lab;`。这张表用了永久表，若改成各自创建同名 TEMPORARY 表，两个窗口都能写成功且谁也不等，实验测到的就成了两份互不相干的数据。

### 6.5 快照还能放过什么错误

假设店铺规定，键盘和鼠标至少一种能立即购买。A 和 B 在 RR 下都看到两种有货。A 判断鼠标有货，准备预留全部键盘。B 判断键盘有货，准备预留全部鼠标。它们分别只更新各自的主键，条件扣减都合法，却能一起把两种商品卖空。两个人没有覆盖同一行，所以单行版本检查也可能全部通过。

可复现这个决策缺陷而不保留坏账。在 A、B 各执行前两句，确认两边都看到 2、3，再分别执行各自 UPDATE，最后分别回滚：

```sql
START TRANSACTION;
SELECT sku,available FROM stock WHERE sku IN (10,20) ORDER BY sku;
-- 仅 A
UPDATE stock SET available=0 WHERE sku=10;
-- 仅 B
UPDATE stock SET available=0 WHERE sku=20;
```

两条 UPDATE 均可完成。修复时所有参与方按统一次序锁定 10、20 两个主键，再检查整个集合并决定。也可以把“至少保留一类”维护在共同的守卫行上，要求每条修改路径都经过它。并发度下降是保护跨行约束的实际成本。

**练习。** 对账程序在 RC 先汇总订单占用 4，再查到键盘可售 1，报丢了 1 件。B 的下单事务真的破坏原子性了吗？

**解。** 可能两句分别位于 B 提交的两侧，旧占用 4 加新库存 1 得到 5。B 提交前是 4 加 2，提交后是 5 加 1，两个状态都正确。用第 2 章的一条普通聚合查询，或同一连接同一 RR 快照读取两份数据。若报表跨主库与副本，两个连接并不共享这个读视图，还要检查复制进度。

#### 把写偏差改造成必然相遇的两次决定

上面的跨行条件可以用一个更小的布尔模型精确检验。把“现在仍然开放购买”记成 1，暂停记成 0。规定两类商品中至少一类开放。暂停一个类别不实际扣库存，因此能安全地在练习表提交坏状态，再尝试修复。

```sql
-- A，自动提交
CREATE TABLE gate_lab (
  sku INT PRIMARY KEY, enabled TINYINT NOT NULL CHECK(enabled IN (0,1))
) ENGINE=InnoDB;
INSERT INTO gate_lab VALUES (10,1),(20,1);
```

A、B 各执行下面三句，读到 2 后都先停。这里加总只是把两行布尔值压成一个决策数字。

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT SUM(enabled) AS open_types FROM gate_lab;
```

```sql
-- A
UPDATE gate_lab SET enabled=0 WHERE sku=10 AND enabled=1;
-- B
UPDATE gate_lab SET enabled=0 WHERE sku=20 AND enabled=1;
-- A 先提交
COMMIT;
-- B 再查，然后提交
SELECT sku,enabled FROM gate_lab ORDER BY sku;
COMMIT;
SELECT SUM(enabled) FROM gate_lab;
```

B 在提交前看到 10 仍开、20 已关，所以即使程序又做一次普通检查也会通过。提交后全新查询得 0。画两条依赖，一条是 A 的决策依赖 B 后来关闭的 20，一条是 B 的决策依赖 A 后来关闭的 10。若真按 A 在前串行执行，B 必须看到只剩一种而拒绝。若按 B 在前，A 应拒绝。两种合法顺序都解释不了两个同时成功。

修复时先让 A 在事务外执行 `UPDATE gate_lab SET enabled=1;`。这次两边用如下相同的入口，但先让 A 读完两句，B 才开始。把两个主键拆成两句，以便知道在哪一条等待。

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT enabled INTO @k FROM gate_lab WHERE sku=10 FOR UPDATE;
SELECT enabled INTO @m FROM gate_lab WHERE sku=20 FOR UPDATE;
```

B 停在 10，尚未执行读 20 那句。A 已经拿到 (1,1)，执行以下两句。

```sql
UPDATE gate_lab SET enabled=0 WHERE sku=10 AND enabled=1 AND @m=1;
COMMIT;
```

B 第一条锁定读返回，补完第二条，再执行下段。即使 B 早先做过普通读，也只许使用刚才两条锁定读的返回值。

```sql
SELECT @k,@m;
UPDATE gate_lab SET enabled=0 WHERE sku=20 AND enabled=1 AND @k=1;
SELECT ROW_COUNT();
COMMIT;
SELECT * FROM gate_lab ORDER BY sku;
DROP TABLE gate_lab;
```

B 的变量为 (0,1)，更新 0 行，最终 20 仍开放。为了让这个证明成立，两个主键必须预先存在且不能被移走。SELECT INTO 遇到空结果时可能保留原变量并给警告，所以可变商品集要验证读到了全部预期行。若成员随时可增删，考虑按店铺锁一条始终存在的父记录，所有改成员、改开放状态的路径都遵守，再在锁内读当前状态。只让下架接口守规矩，后台批处理绕过它，证明立即失效。[锁定读取的用途](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html)与[SELECT INTO 无结果行为](https://dev.mysql.com/doc/refman/8.0/en/select-into.html)

## 7. MVCC 原理

### 7.1 两个顾客怎么同时读到 2 和 1

第 6 章 B 提交后，主键 10 的当前记录里只需要保存一份最新库存。早先建立快照的 A 却还能读到 2。直觉上可以在 A 开始时拷贝全库，但即使 A 只查一个 SKU，这种做法也要复制全部历史订单。InnoDB 把问题倒过来：读者记下一个很小的判断依据，写者保存足以恢复旧状态的修改历史。读到一行时才决定沿历史退多远。这就是多版本并发控制（MVCC）在这里解决的问题。

聚簇记录中有几个对应用隐藏的字段。`DB_TRX_ID` 占 6 字节，标记最近插入或更新该记录的事务。`DB_ROLL_PTR` 占 7 字节，指向相应回滚信息。只有需要引擎生成隐藏聚簇键时才要用 6 字节 `DB_ROW_ID` 充当行标识。我们的两张表都有显式主键。[InnoDB 多版本实现](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)

```mermaid
flowchart LR
    %% narrow: TD
    R[当前余量0] -->|回滚指针| U[撤销第二次扣减]
    U --> B[重建余量1]
    B --> V[撤销第一次扣减]
    V --> C[重建余量2]
```

图中的“余量 1”可以是读者利用 undo 临时重建出的记录。真实 undo 不必每次保存一整行副本，它保存还原所需信息，包括继续追溯所需的旧系统字段。更新会改变当前记录，把恢复旧版本所需的信息写进 undo。把图理解成一串逻辑版本比较方便，别推导出“数据页上的旧记录从来不被改写”。

还有两个边界。新插入行对旧视图不可见且没有更早的行，追到头就是不存在。删除通常先打删除标记，若删除对当前视图可见，应返回不存在，不能继续捞出更早的活行。若删除不可见，才需要沿历史重建删除之前的内容。

### 7.2 只存一个最大的已提交编号为什么会错

事务编号标识写入者。事务可以开始很早，先做普通读，到后来才获得读写事务 ID。只读事务甚至可以一直没有常规读写 ID。编号的大小不能代表提交顺序。

设 101 改了鼠标后等很久，102 改键盘很快就提交。此时若只记“最大已提交为 102”，就会把 101 尚未提交的鼠标也读出来。若只允许读取 101 以前的版本，又会错过已经提交的 102。必须在一个区间内记住尚未完成的写事务，才能识别这种空洞。

下面按 MySQL 8.0 的 [ReadView 类定义](https://dev.mysql.com/doc/dev/mysql-server/8.0.45/classReadView.html) 给字段换上容易推理的名字。上下界的英文名字很容易记反，先用数轴想。

| 教学记号 | 源码字段 | 创建视图时的含义 |
|---|---|---|
| self | m_creator_trx_id | 创建者自己的读写事务 ID，尚未获分配时可为 0 |
| active | m_ids | 视图记录的其他活跃读写事务 ID 集合 |
| L | m_up_limit_id | 小于它的版本号通过可见性检查 |
| H | m_low_limit_id | 从它开始的其他新事务版本不可见 |

简化模型中 H 取创建时下一可分配 ID 的边界，L 取 active 的最小值，集合为空则取 H。这里讨论普通用户表的版本判定，省略内部事务与分配间隔。H 不能靠“当前活跃最大号加一”算出。例如 101 仍活跃，102 至 150 都已提交，151 尚未分配，此时 H 可以是 151，绝不能用 102。用于清理历史的事务序列边界也不要混作行可见性边界。

```text
visible(writer, view):
    if writer == view.self: return true
    if writer < view.L:     return true
    if writer >= view.H:    return false
    return writer not in view.active

read(current, view):
    while current exists:
        if visible(current.writer, view):
            if current.deleted: return ABSENT
            return current
        current = rebuild_previous(current)
    return ABSENT
```

这是逻辑伪代码。先单独判断自己的写入很重要。先读后写的事务可能在创建视图之后才分到 ID，这个编号甚至能达到原来的 H，自己仍要读到自己的修改。落在中间区间也只检查**视图创建时**的集合。若每次回到实时事务表里查 101 是否已经提交，RR 的旧快照就会偷偷改变。

<!--lab:my-view-->

### 7.3 把第七页演示里的编号排成合法时间线

下面数字是教学编号，和订单 id、会话连接号、库存 ver 分属四种不同标识。为了让较小的事务编号写出较新的键盘版本，需要明确它先在哪里获得了编号。假定期间没有其他编号消耗。

| 顺序 | 动作 | 键盘行的最新写入者 |
|---|---|---|
| 1 | T0 以 100 写入 v1 并提交 | 100 |
| 2 | T1 先改鼠标，拿到 101，未结束 | 100 |
| 3 | T2 得到 102，改键盘为 v2 并提交 | 102 |
| 4 | T1 此时才改键盘为 v3，仍未提交 | 101 |
| 5 | T3 先改支架取得 103，然后首次普通读键盘 | 101 |

T3 先写支架用的是按主键 UPDATE，之前没有建立一致性读视图。第 5 步做普通读时，系统中活跃的读写事务是 101、103，创建者是 103。演示用 `[101,103]` 表示含自己的活跃名单，并先特判自己。按源码的普通读视图来算，**去掉创建者后的 m_ids 为 [101]，self=103，L=101，H=104**。两种画法对本例三个外部版本的判定一致。演示中的 min、max 是教学边界名，max 代表排他的未来边界。

<!--demo:ReadView版本链可视化.html-->

从头走一次。v3 的 101 等于 L，不能走“小于 L”捷径，查集合命中，跳过。v2 的 102 在区间内但不在集合，说明当时已完成且留下了这个版本，返回 v2。v1 的 100 虽也可见，却没有机会被返回。版本链的顺序是 `101 → 102 → 100`，所以不能先按事务号排序再挑一个最大值。

继续推演演示最后一步。先让 T1 提交释放键盘锁，再让 T4 获得 104、写 v4、提交。T3 保持原 RR 视图且没有亲自改键盘。104 在未来边界，101 仍在冻结名单，跳过两次后还是 102。若 T1 没有先释放锁，T4 就无法先把同一行改完。若 T3 结束后开新事务，此时没有别的修改，就会看到 v4。

#### 把数轴译成一张能运行的判卷表

先不碰真实内部页。只给读者三个输入，链上的位置、写入者、该位置是否表示删除。要输出的是每条链上第一个能通过视图检查的位置。用 SQL 写一次模拟器能发现两种常见错误，按 writer 最大值排序会改变历史，提前删除墓碑会让旧记录复活。墓碑在这里指代表行已被删除的版本。

```sql
WITH versions AS (
  SELECT 'K' AS item,1 AS hop,104 AS writer,0 AS gone
  UNION ALL SELECT 'K',2,101,0
  UNION ALL SELECT 'K',3,102,0
  UNION ALL SELECT 'K',4,100,0
  UNION ALL SELECT 'M',1,102,1
  UNION ALL SELECT 'M',2,100,0
  UNION ALL SELECT 'N',1,104,0
  UNION ALL SELECT 'S',1,103,0
), tested AS (
  SELECT *,CASE
    WHEN writer=103 THEN 1
    WHEN writer<101 THEN 1
    WHEN writer>=104 THEN 0
    WHEN writer IN (101) THEN 0
    ELSE 1 END AS can_see
  FROM versions
), choices AS (
  SELECT *,ROW_NUMBER() OVER (PARTITION BY item ORDER BY hop) AS pick
  FROM tested WHERE can_see=1
)
SELECT item,hop,writer,gone FROM choices WHERE pick=1 ORDER BY item;
```

四个字母代表四条独立的练习链，沿用 self=103 的视图。K 就是上一节的键盘。M 是另一条在视图建立前已删除的记录。N 是视图后才插入的记录。S 是本事务的写入。先把最终查询换成 `SELECT * FROM tested ORDER BY item,hop;`，用笔从每个字母的第一行开始向下圈第一个 1，再恢复查询。

| 链 | 从近到远的判定 | 圈中的版本 | 用户最终应得到 |
|---|---|---|---|
| K | 0、0、1、1 | 第三跳 102 | 返回该版 |
| M | 1、1 | 第一跳 102 | 已删除，不返回 |
| N | 0 | 没有入选行 | 从未出现 |
| S | 1 | 第一跳 103 | 自己的记录 |

结果集应含 K、M、S 三行。若只要模拟业务可见行，在最外层加 `AND gone=0`，只剩 K、S。故意把它放在 choices 的 WHERE，M 的第一跳在编号前消失，第二跳被编号为 1，输出中错误地多出 M。第 2 章“先取最近再看状态”和“先看状态再取最近”在版本判断中有了另一个具体例子。

再把 K 中第二跳的 writer 从 101 改成 100，同时把第四跳改成 99，作为另一个假定的版本序列。现在第二跳和第三跳都通过，按位置应取 100，按最大号却会取 102。要让新的序列成立，100 需要比 102 更早取得编号，却在 102 释放 K 之后才更新它，并在视图创建前提交。这个练习只实现可见性谓词，不能从查询结果推断真正访问了几页 undo，也没有模拟 purge。字段与分支可对照 [MySQL 8.0 ReadView 源码](https://github.com/mysql/mysql-server/blob/8.0/storage/innobase/include/read0types.h)。

### 7.4 两个窗口实测一条链上的三种读法

本轮只改库存，模拟调拨过程，期间暂不对订单做对账。先核实 SKU 10 为 2，ver 为 0。A：

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT available,ver FROM stock WHERE sku=10;
```

B 自动提交开启，逐句提交两个版本：

```sql
UPDATE stock SET available=available-1,ver=ver+1 WHERE sku=10;
UPDATE stock SET available=available-1,ver=ver+1 WHERE sku=10;
SELECT available,ver FROM stock WHERE sku=10;
```

B 得到 (0,2)。回 A：

```sql
SELECT available,ver FROM stock WHERE sku=10;
SELECT available,ver FROM stock WHERE sku=10 FOR UPDATE;
SELECT available,ver FROM stock WHERE sku=10;
UPDATE stock SET available=available+1,ver=ver+1 WHERE sku=10;
SELECT available,ver FROM stock WHERE sku=10;
ROLLBACK;
```

三个读数先是 (2,0)、(0,2)、(2,0)。锁定读取得当前记录的锁，没有把原视图替换掉。随后 UPDATE 以当前的 0 为基础加 1，最后普通读返回自己的 (1,3)。它和历史上的 (1,1) 数量相同，版本不同。这也解释了为什么只打印一个库存数字可能得出错误结论。A 回滚后 B 执行：

```sql
SELECT available,ver FROM stock WHERE sku=10;
UPDATE stock SET available=2,ver=0 WHERE sku=10;
```

应先读到 (0,2)，回滚只撤销 A 的修改。B 的两次提交仍在。把 A 改为 RC 重演，B 连续提交后，A 后续三次读都应是 (0,2)。清理步骤相同。

<!--lab:my-chain-->

#### 从二级键的两端同时看一次搬家

主键不变，索引里的分类从 A 改到 B，旧快照从哪里找到它？上面的库存实验没有修改二级索引列，所以还回答不了。做一张只有两行的共享表。用不同的 payload 观察回表读到的是哪一版。

```sql
-- B，自动提交
CREATE TABLE mv_lab (
 id INT PRIMARY KEY, bucket INT NOT NULL, payload VARCHAR(20) NOT NULL,
 KEY by_bucket(bucket)
) ENGINE=InnoDB;
INSERT INTO mv_lab VALUES (1,10,'old'),(2,10,'stay');
-- A
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT id,bucket,payload FROM mv_lab ORDER BY id;
-- B
START TRANSACTION;
UPDATE mv_lab SET bucket=20,payload='moved' WHERE id=1;
DELETE FROM mv_lab WHERE id=2;
INSERT INTO mv_lab VALUES (3,10,'new');
COMMIT;
```

B 没有把旧键中的数字直接改掉再留在原位置。若那样做，二级键的排序就会被破坏。逻辑上要从 (10,1) 移到 (20,1)，同时让旧读者还能重建旧成员。画两张纸，别把主键历史和二级记录混成一条链。

```text
按 bucket 找候选                 按 id 回到聚簇记录判断
(10,1) 旧位置，已标删    ─┐
(20,1) 新位置            ─┴→ id 1  moved,20   ← old,10
(10,2) 已标删             → id 2  删除        ← stay,10
(10,3) 新插入             → id 3  new,10      ← 无
```

在 A 保持旧事务、B 已自动提交的状态下，两边都运行下面三句。强制索引只是为了让两条入口可比较。

```sql
SELECT id FROM mv_lab FORCE INDEX(by_bucket) WHERE bucket=10 ORDER BY id;
SELECT id,payload FROM mv_lab FORCE INDEX(by_bucket) WHERE bucket=20;
SELECT id,bucket,payload FROM mv_lab FORCE INDEX(PRIMARY) ORDER BY id;
```

| 入口 | A | B |
|---|---|---|
| 旧桶，只取编号 | 1、2 | 3 |
| 新桶，带内容 | 空 | 1，moved |
| 主键遍历 | 1 old、2 stay | 1 moved、3 new |

若 A 在新桶找到 (20,1)，再沿主键重建出对自己可见的 (1,10,old)，还需检查它能否代表这个二级条目。它属于 10，不能从 20 返回。反过来，在旧桶只看删除标志立即丢弃也会漏掉 A 要的 1、2。二级条目不像聚簇记录那样携带完整的逐行版本信息，InnoDB 在需要时借助聚簇记录判定版本及条目对应关系。这正是“查询列都在索引内”和“全过程不查聚簇树”之间的缝隙。[二级索引与 MVCC](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)

先不要让 A 结束。执行一条有点出人意料的语句，看看旧视图中从未有过的 3 能否被它改到。

```sql
-- A
UPDATE mv_lab SET payload='mine' WHERE id=3;
SELECT ROW_COUNT();
SELECT id,bucket,payload FROM mv_lab ORDER BY id;
ROLLBACK;
SELECT id,bucket,payload FROM mv_lab ORDER BY id;
DROP TABLE mv_lab;
```

A 的 UPDATE 找到当前的 3，影响 1 行。紧随的普通读同时看到 1 old、2 stay、3 mine。这个三行组合没有在任何一次提交后存在过。旧视图保留了 1、2，本事务又让 3 以自己的新版本出现。回滚后重新读取才是 1 moved、3 new。A 回滚没有撤销 B 的插入。若业务试图用一笔会修改数据的长事务导出“开始时的全部行”，这就是反例。只读报表可在 RR 中显式选择 `START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY`，让误写普通持久表的行为尽早暴露。[一致性读对本事务修改的例外](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html)

### 7.5 为什么一条慢报表会拖累写入系统

一笔事务提交以后，其更新 undo 可能仍是旧视图唯一能追到历史的路径。后台 purge 需要等到没有相关旧视图依赖这些历史，才可以清理不再需要的更新历史与删除标记。插入 undo 主要用于回滚，新行在插入之前并不存在，提交后通常无需靠它重建旧行。长时间持有旧快照会让历史累积，热点行重建路径也可能变长。[Undo 日志](https://dev.mysql.com/doc/refman/8.0/en/innodb-undo-logs.html)

```sql
SELECT trx_mysql_thread_id,trx_started,trx_state,
       trx_rows_locked,trx_rows_modified,trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
SHOW ENGINE INNODB STATUS;
```

在 B 观察仍未结束的 A。检查开始时间、连接号、当前语句和 InnoDB 状态中的 History list length 趋势。空闲事务此刻可能没有正在跑的 SQL，`trx_query` 为空不代表事务已结束。历史列表长度也不能直接换算成行数或字节。先关联应用请求和事务边界，排查漏掉的 commit、报表长时间拉取、异常路径未归还连接。

把大报表切成多批短事务有利于释放快照，却可能读到不同时点。若财务要求同一截面，可在有明确截止点的副本或导出快照上处理，记录截止位置。若只是逐条扫待处理任务，可使用按稳定主键推进的短批次，并对并发变更做重扫与去重。

**练习。** 一个视图 self=57、active={50,54}、L=50、H=60。某行从新到旧为 61、54、56、49。读到谁？如果 56 是删除标记呢？如果最前面又出现 57 写的活记录呢？

**解。** 61 太新，54 当时未完成，56 在中间但不在集合，停在 56。若它记录了可见的删除，答案是无此行，49 不应复活。若 57 自己后来写入新的活记录，先命中自己，直接返回。要构造这样的实际历史，54 必须先从别处取得较小编号，等 56 释放该行后再改，随后依次释放给其他写者。

#### 用短脉冲观察历史保留

不必真的把磁盘填满。A 在 RR 开启事务并普通读取 `SELECT ver FROM stock WHERE sku=30;`，应为 0，保持连接。B 在自动提交模式先执行一次下面的观测语句，记下基线。该指标属于整个实例，只在独立实验环境里讨论趋势。

```sql
SELECT NAME,COUNT,STATUS FROM information_schema.innodb_metrics
WHERE NAME='trx_rseg_history_len';
```

接着 B 将下列三句作为一组执行两遍。每一句都是一笔独立提交，改的是练习用版本号，数量不动。

```sql
UPDATE stock SET ver=ver+1 WHERE sku=30;
UPDATE stock SET ver=ver+1 WHERE sku=30;
UPDATE stock SET ver=ver+1 WHERE sku=30;
```

B 查询版本应为 6。A 普通读仍为 0。再取一次指标并记录时间。A 结束事务后再次查询也为 6，再由 B 在确认没有其他写者的前提下执行 `UPDATE stock SET ver=0 WHERE sku=30 AND ver=6;`。最后间隔观察几次指标。旧视图不再要求保留这段历史，后台才有机会清理。若返回空、指标未启用或没有权限，保留两个版本读数即可，不要为练习改变全局采集开关。

将六次 UPDATE 包在同一个事务里再做一轮。两轮最终版本差都是 6，提交次数却从六次变一次。第二轮在 B 提交以前，新开的普通 RC 读取也看不到中间的 1 到 5。由此能看出三个量各有单位，业务字段修改次数、需要保留的历史日志组织单元和实际空间占用不能彼此替代。即使历史长度后来降下去，文件也不必立刻缩小。遇到持续增长，先画最老视图的时间段、写入速率和清理进度，确认长事务结束后趋势是否改变。[InnoDB 历史清理](https://dev.mysql.com/doc/refman/8.0/en/innodb-purge-configuration.html)

回到报表的批次大小。假定一共 120 万行，稳定读取和处理速度为每秒 2000 行，单次连续读至少持有快照 600 秒。每 2 万行结束一次事务，单批处理约 10 秒，共 60 批。若第 1 批已经读过订单 101，第 60 批才读对应的支付更正，跨批汇总就可能混合两个截面。把批次调小只能缩短单个视图的寿命。要同时保留严格截面，可以先在固定一致性视图中把需要的列快速导出，再把慢速的 Java 转换、压缩和网络交付移到事务外。若仅导出主键而稍后回库取金额，金额可能已经改变，仍然没有固定报表事实。

## 8. 锁机制

### 8.1 从等待的那一秒认识锁

A 想确保订单 105 在检查到修改之间不变。普通快照只能让 A 重读旧状态，挡不住付款线程修改它。A 需要向引擎声明“我将按这个结果行动”。在显式事务里用 `FOR SHARE` 取共享锁 S，其他人也可持有 S。用 `FOR UPDATE` 取排他锁 X，其他事务对同一记录要求 S 或 X 都要等。普通一致性读通常仍能读历史。

```sql
-- A
START TRANSACTION;
SELECT status FROM orders WHERE id=105 FOR SHARE;
-- B
START TRANSACTION;
SELECT status FROM orders WHERE id=105 FOR SHARE;
SELECT status FROM orders WHERE id=105 FOR UPDATE NOWAIT;
```

B 的共享读成功，升级时因 A 的共享锁而立即报锁不可用。两边分别回滚。`NOWAIT` 让调用方快速放弃，`SKIP LOCKED` 会略过被其他事务锁住的候选行，适合多工作者抢任务。若订单详情接口把略过解释成订单不存在，就产生了业务错误。两者针对行锁等待，不能消除所有层次的等待。[锁定读](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html)

记录锁之外，表上还有意向锁 IS 和 IX，表示下层已有或准备申请共享、排他锁。两个事务各持有 IX 可以改不同的行，整表排他请求则能通过表级兼容性判断要不要等，无需逐一检查每把行锁。Server 层还有元数据锁 MDL，保护表结构在使用期间稳定。一个忘记结束的只读事务也可能让 ALTER TABLE 排队。此时只查行锁等待会漏掉原因。

### 8.2 所谓行锁，落在索引的什么地方

先只看 stock 的主键，按序有 10、20、30。相邻记录间还可以插入许多新键。若只锁已经存在的 20，别人仍可插 15，范围查询下次就多一行。InnoDB 把“保护记录”和“禁止某段新插入”分开，再按需要组合。

```text
负无穷    10           20           30     正无穷
          |----间隙----|            |
                      [20]             记录锁
          (10,        20)              间隙锁
          (10,        20]              临键锁
                                   (30, +∞)  尾间隙
```

- Record lock 保护一条索引记录。RR 通过唯一索引完整等值查找已存在的唯一行时，通常只需相应记录锁。
- Gap lock 抑制往开区间插入，不保护端点记录本身。不同事务的纯间隙锁可以共存，即使监控上分别写 S 和 X。它们的用途都是阻止插入。
- Next-key lock 是记录锁和其前方间隙的组合。最后一段通过比真实键都大的伪记录 supremum 表示。
- Insert intention 是插入前声明要进入某个间隙的特殊意向。两个插入若目标位置不同通常可以并行，但遇到已有禁止插入的范围保护会等。

在二级索引里，这些区间按二级键连同主键定位信息排列。`status='NEW'` 如果走某个状态索引，锁的邻居与按订单编号排列的邻居可能完全不同。通过二级索引做排他锁定还可能回到聚簇记录加锁。[InnoDB 锁类型](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking.html)

<!--lab:my-intent-->

### 8.3 实验一，已有键和缺失键只差五个单位

A 在 RR 锁住 20：

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT sku FROM stock WHERE sku=20 FOR UPDATE;
```

B 插入 15，应立即成功，再回滚：

```sql
START TRANSACTION;
INSERT INTO stock(sku,title,initial_qty,available) VALUES (15,'线材',1,1);
ROLLBACK;
```

A 回滚，重新开始，换成不存在的 15：

```sql
ROLLBACK;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT sku FROM stock WHERE sku=15 FOR UPDATE;
```

返回空。B 这次先只运行下面两句：

```sql
START TRANSACTION;
INSERT INTO stock(sku,title,initial_qty,available) VALUES (16,'转接头',1,1);
```

16 与 15 不相等，却同在 (10,20) 内，B 应等待。A 此时仍能执行下一节的监控 SQL。然后 A `ROLLBACK;`，B 插入返回，B 也 `ROLLBACK;`。若等待超时先发生，先清理双方事务再重做。把 A 改成 RC 再做缺失键实验，一般能插入。RC 对搜索和索引扫描通常不用间隙锁，外键和重复键检查仍有例外。

这里有个细节：前一轮回滚的插入若留下影响观察的中间状态，要用 `SELECT sku FROM stock ORDER BY sku` 验证基线，避免其他连接同时插入。这项实验依赖相邻键，不能把真实仓库的稠密编号直接套进图里。

<!--lab:my-interval-->

### 8.4 用证据找出阻塞者

B 正等待时，在 A 或有权限的观察窗口执行：

```sql
SELECT r.THREAD_ID AS waiting_thread,b.THREAD_ID AS blocking_thread,
       r.OBJECT_NAME,r.INDEX_NAME,r.LOCK_MODE AS requested,
       b.LOCK_MODE AS held,r.LOCK_DATA
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS r
  ON r.ENGINE=w.ENGINE
 AND r.ENGINE_LOCK_ID=w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS b
  ON b.ENGINE=w.ENGINE
 AND b.ENGINE_LOCK_ID=w.BLOCKING_ENGINE_LOCK_ID
WHERE r.OBJECT_SCHEMA='forge_shop';
```

看 `stock`、`PRIMARY`、请求模式中的 INSERT_INTENTION 和阻塞方的间隙信息。LOCK_DATA 可能显示右端记录 20，因为间隙附着在其后的索引记录上，也可能因页状态等原因拿不到内容。这里的 THREAD_ID 是 Performance Schema 线程编号，要用 `performance_schema.threads` 的 PROCESSLIST_ID 对应客户端连接号。[锁等待表](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-data-lock-waits-table.html)

另做一轮范围实验。A 开启 RR 事务后执行：

```sql
SELECT sku FROM stock FORCE INDEX(PRIMARY)
WHERE sku>10 AND sku<=20 FOR UPDATE;
```

B 分两轮试插 15 和 25，每轮都回滚。15 在受保护范围内，应受阻。25 用来探查扫描在哪里停止。先给出你的预期，再看索引记录和锁模式。精确命中唯一主键上界时，引擎可能知道不用再向后走。换成非唯一二级索引或改成未命中的上界，停止位置可能不同。SQL 的数学区间给出需要保护的行，实际扫描还可能经过边界外记录。没有合适索引时可能扫描并锁住大量记录，表现得像锁表，却不能由此断言发生了行锁升级。

#### 不改锁定条件，只换索引，谁会被拦住

先给一个可证伪的预测。A 只要仓库 1 中状态为 1 的任务。B 想修改仓库 1 的状态 2 任务。业务上集合互不相交。若 A 为了找到任务而沿主键逐行判断，B 仍可能等。用独立表消除外键、请求键和订单样本的干扰。

```sql
-- A，自动提交
CREATE TABLE pick_lab (
  id INT PRIMARY KEY, depot INT NOT NULL, phase INT NOT NULL,
  note INT NOT NULL DEFAULT 0,
  KEY by_phase(depot,phase,id)
) ENGINE=InnoDB;
INSERT INTO pick_lab(id,depot,phase) VALUES
 (11,1,1),(12,1,2),(13,1,1),(14,2,1),(15,1,2);
EXPLAIN SELECT id FROM pick_lab FORCE INDEX(PRIMARY)
WHERE depot=1 AND phase=1 FOR UPDATE;
EXPLAIN SELECT id FROM pick_lab FORCE INDEX(by_phase)
WHERE depot=1 AND phase=1 FOR UPDATE;
```

```text
主键顺序     11     12     13     14     15
命中          是     否     是     否     否

二级顺序    (1,1,11) (1,1,13) | (1,2,12) (1,2,15) | (2,1,14)
                 目标前缀       |    同仓不同状态     | 另一仓
```

第一轮 A 在 RR 做全扫。B 先用 NOWAIT 探针，避免靠秒表判断是否冲突。每一次探针都在独立事务里做，报错也要手动回滚。

```sql
-- A
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT id FROM pick_lab FORCE INDEX(PRIMARY)
WHERE depot=1 AND phase=1 FOR UPDATE;
-- B
START TRANSACTION;
SELECT id FROM pick_lab WHERE id=15 FOR UPDATE NOWAIT;
ROLLBACK;
```

A 返回的集合是 11、13。B 在预期的 RR 全扫描路径上会报 3572。回 A 用监控表读取自己的锁，再 ROLLBACK。若监控权限不足，保留计划和 B 的结果。

```sql
SELECT index_name,lock_type,lock_mode,lock_data
FROM performance_schema.data_locks
WHERE object_schema='forge_shop' AND object_name='pick_lab'
  AND thread_id=(SELECT thread_id FROM performance_schema.threads
                 WHERE processlist_id=CONNECTION_ID())
ORDER BY index_name,lock_data;
ROLLBACK;
```

第二轮 A 重开 RR，仅把 PRIMARY 换成 by_phase。B 对 15 的主键探针应能取到行，再对 13 另开一轮探针，应冲突。A 即使只投影 id，也要为排他锁定的二级命中项取得对应的聚簇记录锁。这里刻意选第二个非目标键 15，避开紧挨目标段的 12。边界上可能只保护前方间隙，看到锁数据写着 12 时要把 LOCK_MODE 一起读，不能直接推断改 12 的非索引列一定等。

第三轮恢复 PRIMARY，A 改成 READ COMMITTED。等 A 的语句完整返回后再让 B 探 15，通常能成功，非匹配记录锁可以在判断条件后释放。13 仍应冲突。三轮每次都让 A、B 回滚，再开始下一轮。若观察不同，先核对实际计划、级别、连接和遗留事务。[不同语句设置的锁](https://dev.mysql.com/doc/refman/8.0/en/innodb-locks-set.html)与[RC 释放非匹配锁的条件](https://dev.mysql.com/doc/refman/8.0/en/innodb-transaction-isolation-levels.html)

#### 一次超时后，第一把锁还在吗

保留 pick_lab。A 持有 13，B 先改 15 再改 13。这一次故意让等待自然超时。下列超时参数只改 B 会话，先记原值。

```sql
-- A
START TRANSACTION;
SELECT id FROM pick_lab WHERE id=13 FOR UPDATE;
-- B
SET @old_wait=@@session.innodb_lock_wait_timeout;
SELECT @@global.innodb_rollback_on_timeout;
SET SESSION innodb_lock_wait_timeout=2;
START TRANSACTION;
UPDATE pick_lab SET note=note+1 WHERE id=15;
UPDATE pick_lab SET note=note+1 WHERE id=13;
```

B 第二条通常约两秒后收到 1205。先别急着回滚，保持原连接。B 查 `SELECT note FROM pick_lab WHERE id=15;`。A 再发 `SELECT id FROM pick_lab WHERE id=15 FOR UPDATE NOWAIT;`。这时 B 已经结束对 13 的等待，所以没有等待环。

| 超时回滚配置 | B 读自己的 15 | A 探测 15 | 可得结论 |
|---|---:|---|---|
| 默认 OFF | 1 | 立即报锁不可得 | 第一句及它的锁仍在 |
| ON | 0 | 取得 15 | 超时已经触发整笔回滚 |

若客户端遇错自动回滚，第一行实验也会表现得像第二行，先检查事务控制。B 执行 `ROLLBACK;` 和 `SET SESSION innodb_lock_wait_timeout=@old_wait;`。A 再探 15 应成功，随即回滚。新事务读所有 note 都应为 0。现在若两个计数代表同一次成对调度，正确重试要从读取两项当前状态重新开始。仅补 13 在整笔已撤销时漏掉 15，保留旧事务重新加两次又可能把 15 加到 2。把清理和重试放在同一层才能排除这两种分支。[超时与事务回滚](https://dev.mysql.com/doc/refman/8.0/en/innodb-error-handling.html)

若要进一步试 SKIP LOCKED，让 A 单独锁住 11，B 在显式事务里按 `WHERE depot=1 AND phase=1 ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED` 领取，预期得到 13。B 必须在提交前更新任务的领取状态，否则释放锁后同一条任务可以立刻被再领。若 11 长期被占，领取顺序也不再严格先进先出。两边都回滚，最后在无事务时执行 `DROP TABLE pick_lab;`。

### 8.5 实验二，制造一个等待环

确认双方没有遗留事务，检查 `SELECT @@innodb_deadlock_detect;`。A、B 各自先拿一把锁。

```sql
-- A1
START TRANSACTION;
SELECT sku FROM stock WHERE sku=10 FOR UPDATE;
-- B1
START TRANSACTION;
SELECT sku FROM stock WHERE sku=20 FOR UPDATE;
-- A2，停在等待
SELECT sku FROM stock WHERE sku=20 FOR UPDATE;
-- B2
SELECT sku FROM stock WHERE sku=10 FOR UPDATE;
```

```mermaid
flowchart LR
    A[A持有10] -->|等20| B[B持有20]
    B -->|等10| A
```

只到 A2 时存在单向等待，B 若结束，A 就能继续。B2 把图闭合，双方都无法自行走到释放步骤。开启死锁检测时通常有一方收到 1213，整个受害事务被回滚，另一方继续。不要假定最后执行的一方必输。检测关闭时可能等到锁超时。让两个窗口都显式回滚并查看最近一次报告：

```sql
SHOW ENGINE INNODB STATUS;
```

找 LATEST DETECTED DEADLOCK，按事务分组读正在执行的 SQL、已持有的锁、正在请求的锁和回滚选择。报告可能已被后来的死锁覆盖。只看最后两条 SELECT，可能看不见各自更早锁住第一件商品的语句，应用要记录整笔事务的商品顺序。

<!--lab:my-cycle-->

### 8.6 让重试不会把故障放大

将一张购物车里的重复 SKU 先合并，按 SKU 递增逐个按主键加锁。两个请求都先取 10，再取 20，第二个请求就会在还没持有 20 时等待，前一个可以走完。仅把 IN 列表写成升序不能证明物理访问顺序。还要检查唯一键、外键、批处理与取消路径是否带来其他锁。

| 信号 | 事务可能的状态 | 应用动作 |
|---|---|---|
| 1213 死锁 | 受害事务已整体回滚 | 整笔从头重读、重算、重试 |
| 1205 锁等待超时 | 默认只回滚超时语句 | 显式回滚整笔，检查持锁时间 |
| 1062 重复键 | 先前语句可能仍有效 | 回滚后按冲突键核实业务结果 |
| 提交时断开 | 提交结果未知 | 用请求号查主库并幂等恢复 |

重试要有总截止时间、次数上限和随机退避。原请求超时后，如果网关、服务和 DAO 各自最多尝试三次，一次购买可能引发 27 次访问。把重试集中到理解完整事务语义的那层，保留原请求号。对热点商品先限并发，缩短临界区，网络回调放在锁外。[死锁处理建议](https://dev.mysql.com/doc/refman/8.0/en/innodb-deadlocks-handling.html)

**练习。** 两个事务都查同一缺失请求键 `FOR UPDATE`，都读到空，就都能安全插入吗？

**解。** 两个纯间隙保护可以同时存在。随后双方申请插入意向时可能互相等待，触发死锁。若都只是普通读，双方更容易同时判断不存在。最终用非空唯一键约束至多一行，配合重复键核实和死锁重试。把“查询为空”当作已经获得唯一创建权，是并发协议里的漏洞。

#### 给重试循环一次可以按时结束的考试

把 1205 直接放进无限循环，故障一来就会积累越来越多的等待者。假设调用者只愿等 2500 ms，预留 300 ms 给回滚、归还和答复，计划每次尝试最多使用 1000 ms，第一次退避选在 0 到 100 ms。若第一次在第 1000 ms 收到明确的语句超时，清理用去 50 ms，随机退避 80 ms，到 1130 ms 时还剩 1370 ms，扣除预留后够一次 1000 ms。若这次也耗尽，结束时至少已到 2130 ms，连下一次完整尝试的预算都没有，不能只因设置了“最多三次”就继续发第三次。

把尝试拆成下面几行伪代码。每次 run_transaction 都必须拿到一笔全新的事务，重新读取条件并计算写入。返回值里的 phase 是驱动调用前记录的阶段，不能在异常发生后根据错误消息猜。

```text
for attempt in 1..3:
    if remaining() < attemptBudget + cleanupReserve: break
    outcome = run_transaction(originalRequest, attemptBudget)
    if outcome.businessRejectionAfterRollback: return outcome.reason
    if outcome.commitAcknowledged: return accepted
    if outcome.commitSent: return resolve_by_original_key
    if not outcome.rollbackConfirmed: return isolate_and_investigate
    if outcome.error == 1062: return inspect_conflicting_key
    if outcome.error not in {1205,1213}: return non_retryable
    if attempt == 3: break
    delay = random_between(0, min(400, 100 * 2^(attempt-1)))
    if remaining() < delay + attemptBudget + cleanupReserve: break
    sleep_without_connection(delay)
return retry_budget_exhausted
```

这里 ^ 表示数学乘方。死锁受害者由服务端整笔回滚，应用仍需结束失败调用的连接上下文。若无法确认清理，隔离连接并核实业务状态。数据库缺货、输入非法等正常业务失败应在 run_transaction 内明确结束并直接返回对应业务结果，不走异常重试。回滚确认之前不得归还一条可能还持有 15 的连接。退避放到归还之后，避免睡眠线程占住连接池。

预算还缺一个容易忽略的实现条件。innodb_lock_wait_timeout 以秒计，管的是行锁等待，不能用它给整个 Java 方法设毫秒级截止点。一次事务可先后等多把锁，还可能卡在取连接、网络读取、元数据锁或提交回执。实际工程要把剩余时间传入各阶段，核对驱动超时和取消的语义，单独处理取消后服务器仍可能完成提交的情况。上面的算术是在给调度逻辑出题，不保证数据库会在整整一秒后结束。[InnoDB 等锁参数说明](https://dev.mysql.com/doc/refman/8.0/en/innodb-parameters.html#sysvar_innodb_lock_wait_timeout)

验收时可给 run_transaction 提供三组假结果并记录调用次数。第一组返回明确回滚的 1213，再成功，只能出现两笔完整尝试。第二组返回已发提交但连接断开，即使还有 2300 ms 也应进入查证。第三组返回 1205 且回滚本身失败，必须隔离连接。最后核对每次调用的请求号一致，退避期间持有连接数为零，只有确认成功的业务写入才进入后续履约。

### 8.7 一次加列申请为什么让订单列表也停住了

业务想给订单增加可空的渠道号，下一个版本还想按渠道查最近一单。变更单上写“只加一个 INT，允许在线执行”。先把它拆成两项。旧行怎样解释这个新列，查询怎样得到一棵已经按渠道排好全部旧行的树？前者在满足限制时可以靠改元数据完成，后者必须处理存量记录。把两项放进同一个 ALTER，就不能用其中最便宜那项的承诺估算整体。

#### 第一次执行，故意让它等不到锁

在空闲的 forge_shop 里做永久练习表。A 负责建表并保留一次普通读，B 负责改表。权限允许时再开一个只做观察的 C，仍先 USE。练习表只用到几列，特意没有外键。生产表的外键依赖会扩大需要检查的对象范围。

```sql
-- A
CREATE TABLE ddl_lab (
  id BIGINT PRIMARY KEY, created_at DATETIME(6) NOT NULL
) ENGINE=InnoDB;
INSERT INTO ddl_lab SELECT id,created_at FROM orders;
START TRANSACTION;
SELECT COUNT(*) FROM ddl_lab;
SELECT CONNECTION_ID();
-- B，确认本连接没有其他待提交事务
SELECT CONNECTION_ID();
SET @mdl_old=@@session.lock_wait_timeout;
SET SESSION lock_wait_timeout=30;
ALTER TABLE ddl_lab ADD COLUMN channel INT NULL, ALGORITHM=INSTANT;
```

A 的结果是 5，语句早就返回。B 在支持这次 INSTANT 操作的 MySQL 8.0 环境中仍应等。把下面的观测语句提前准备好，B 发出后在 A 或 C 运行。它只查监控表。若 C 先去查 ddl_lab，C 自己也可能排在队尾。

```sql
SELECT t.processlist_id AS conn,t.processlist_state AS state_now,
       m.object_name,m.lock_type,m.lock_duration,m.lock_status
FROM performance_schema.metadata_locks m
JOIN performance_schema.threads t ON t.thread_id=m.owner_thread_id
WHERE m.object_type='TABLE' AND m.object_schema='forge_shop'
  AND m.object_name='ddl_lab'
ORDER BY conn,m.lock_status;
```

找 A 的 GRANTED 和事务期限，找 B 的 PENDING 排他请求。B 还可能持有别的已授予锁，所以不能按连接只留一行。A 处于空闲时 state_now 可以为空。若什么都没有，查权限和 `performance_schema.setup_instruments` 中 `wait/lock/metadata/sql/mdl` 是否启用。观测时间太晚也会错过等待。[元数据锁表](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-metadata-locks-table.html)

```mermaid
sequenceDiagram
    participant A as A 报表
    participant B as B 改表
    participant C as C 列表
    A->>A: 持有共享 MDL
    B->>B: 排他 MDL 等 A
    C->>C: 读可能排在 B 后
    B->>B: 超时后退出队列
    C->>C: 可再读旧结构
    A->>A: 结束事务
```

想验证第三步，在完成监控查询之后、B 仍等待时，让自动提交的 C 发 `SELECT id FROM ddl_lab WHERE id=101;`。它只要一行，也可能等到 B 超时才返回 101。A 的共享锁本可与 C 的共享读共存，排队中的排他请求改变了后续调度。此时监控若只看 data_lock_waits，可能一条行锁等待都没有。参阅[元数据锁持续时间与优先级](https://dev.mysql.com/doc/refman/8.0/en/metadata-locking.html)。

让 B 自然超时，典型错误也是 1205，控制这里的是 lock_wait_timeout，调低 innodb_lock_wait_timeout 没有针对这条等待。A 执行 `ROLLBACK;`，B 用 `SHOW CREATE TABLE ddl_lab;` 确认没有 channel。如果第一次实际已经成功，就跳过下段第一句。若报算法不支持，核对版本、引擎与行格式，停止重试并重新评估，不能静默删掉限制。

```sql
-- B
ALTER TABLE ddl_lab ADD COLUMN channel INT NULL, ALGORITHM=INSTANT;
SELECT COUNT(*),COUNT(channel) FROM ddl_lab;
ALTER TABLE ddl_lab ADD INDEX ix_channel(channel,created_at,id),
  ALGORITHM=INPLACE, LOCK=NONE;
SHOW INDEX FROM ddl_lab;
SET SESSION lock_wait_timeout=@mdl_old;
DROP TABLE ddl_lab;
```

计数应为 5、0。旧记录现在能投影出 NULL。索引列表应能按 1、2、3 拼出 ix_channel。LOCK=NONE 要求主体阶段允许并发读写，不消除开始或结束时的元数据协调。INSTANT 只用默认 LOCK 选项。MySQL 8.0.12 起在一定条件下支持瞬时加列，8.0.29 之前只能瞬时加在末尾，之后还要留意行版本数等限制。INPLACE 这个名字本身也不保证不重建表。逐项查[在线 DDL 操作矩阵](https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl-operations.html)和[准备、执行、提交阶段的并发条件](https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl-performance.html)。

#### 第二次评审，把“在线”换成可否决的条件

假定有 4000 万行，演练测得新索引叶条目平均 32 字节，按七成有效装载率先估 `40000000×32/0.7≈18.29 亿字节`，约 1.70 GiB。它还没包括内部页、排序临时文件和并发修改记录。如果可用空间只有 2 GiB，不能因为最终叶页看似放得下就批准。另做压力演练，假设主阶段 600 秒，每秒有 2000 条相关修改，每条平均产生 100 字节在线变更记录，粗估 1.2 亿字节。若流量翻倍而耗时也翻倍，记录量就成了四倍。此处不能用 binlog 每秒字节数直接替代在线变更日志生成率。

| 决定点 | 拿什么证据 | 不满足时怎么做 |
|---|---|---|
| 执行前 | 同小版本、相同行格式和约束的副本实跑，检查现有长事务、临时目录和数据目录 | 排空长读，分开加列与建索引，重新选窗口 |
| 等待排他锁 | PENDING 持续时间、后续请求积压、连接池余量 | 让短等待预算到期，核实 DDL 是否已经完成，再查阻塞事务 |
| 建树期间 | 剩余空间、写延迟、复制应用积压、变更日志容量 | 限制写入或按预案中止，给清理留出时间 |
| 执行后 | 主库与副本真实结构、旧应用写入、新应用读写和计划 | 副本未就绪前不下发依赖新列的查询 |

例如旧程序若用 `INSERT INTO 表 VALUES (...)` 且不列字段，加一个允许 NULL 的普通可见列也可能因值个数不符而失败。先发布显式列名、能读旧结构的版本，随后扩表，验证所有读节点，再打开写入新列的开关。要回退应用时先关依赖，保留兼容列，删除列另行评审。一次反向 ALTER 同样可能等待、重建和丢失新数据。普通 ALTER 还会隐式提交，不能在扣库存事务里用 SAVEPOINT 给它兜底。[空间需求](https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl-space-requirements.html)、[失败条件](https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl-failure-conditions.html)及[隐式提交清单](https://dev.mysql.com/doc/refman/8.0/en/implicit-commit.html)

## 9. 日志体系：binlog、redo log、undo log

### 9.1 一笔订单留下三种不同证据

回到那张 106。把键盘从 2 改到 0，写入一张数量 2 的订单。库存聚簇页变了，订单聚簇页变了，请求唯一索引、SKU 索引和用户时间索引也要增加条目。磁盘上这些页可能离得很远。如果每次提交都要把受影响的所有页同步写完，两笔紧挨着修改同一页的订单就会反复写整页。更棘手的是写完一半断电该怎么办。

先把故障拆成三个问题。订单主动放弃如何撤回？机器突然断电如何补回已经确认的事实？另一台机器如何获得这次业务变更？引擎和 Server 分别保留不同证据。

| 证据 | 记录的对象 | 谁会消费 | 何时不再需要 |
|---|---|---|---|
| undo log | 撤销插入或重建先前值所需信息 | 回滚、历史版本读取 | 事务和相关历史视图不再依赖 |
| redo log | InnoDB 页等内部结构的可重做变更 | 引擎崩溃恢复 | 检查点推进后相应空间可复用 |
| binlog | Server 组织的变更事件及事务边界 | 复制、增量恢复、变更订阅 | 按保留策略，并兼顾恢复和下游消费 |

把库存从 2 扣成 0，概念上 undo 能帮我们找回原值，redo 能把落后的页推进到相应修改位置，ROW 格式 binlog 能让另一张同结构表应用行变化。这里的描述是用途示意，不能把 redo 想成一份可直接运行的 SQL 脚本。undo 所在页本身也会受 redo 保护，否则断电后可能连撤销未提交事务需要的信息都丢失。

### 9.2 WAL 的“先”到底相对于谁

WAL 是 Write-Ahead Logging。一个脏页写回稳定存储前，必须先让恢复该页相关修改所需的日志到达安全位置。这给引擎两个自由：提交时不必等所有数据页写完，缓冲池需要腾空间时也可以写出含未提交变更的页。前者靠重做补齐，后者靠撤销清理。

```mermaid
flowchart TD
    A[执行扣减] --> U[写撤销信息]
    A --> P[修改内存页]
    U --> L[产生重做记录]
    P --> L
    L --> F[日志持久]
    F --> D[脏页可写回]
    F --> T[参与提交裁决]
    D --> K[推进检查点]
```

图表示依赖关系，实际修改过程会产生多条日志。日志先进入内存缓冲，写到操作系统缓存与真正同步到稳定存储也有区别。操作系统尚能运行时，数据库进程崩溃可能保住内核里的数据。整机断电时就不能依赖它。

用一个简化的日志序列号 LSN 推演。假设磁盘库存页停在 80，内存中一次修改推进到 120，另一张订单页推进到 150，相关日志已经持久到 160。若此时断电，恢复可以根据页的已有位置判断还需应用哪些修改。若库存页已经写到 120，就不能无条件把“再减 2”执行第二遍。LSN 是日志进度，和订单编号、事务编号没有换算关系。

检查点记录恢复可以从哪里开始考虑。若某个老脏页仍依赖很早的日志，后面即便刷了很多新页，也不能随意覆盖那段历史。重做空间有限，生成速度长期高于后台推进速度会加大刷脏压力，写请求可能停下来等空间。扩大容量能缓冲突发，无法治好存储长期吞吐不足。[Redo 日志与容量](https://dev.mysql.com/doc/refman/8.0/en/innodb-redo-log.html)

```sql
SELECT @@global.innodb_flush_log_at_trx_commit AS redo_policy,
       @@global.sync_binlog AS binlog_policy,
       @@global.log_bin AS binlog_on,
       @@session.binlog_format AS event_format;
SHOW ENGINE INNODB STATUS;
```

在 LOG 段找当前序列、已刷位置和最近检查点。用同一时刻的值相减，当前位置减已刷位置反映尚未刷出的距离，当前位置减检查点反映恢复和空间复用方面的压力。不要把差值解读成丢了多少单。一张大订单与一张小订单产生的日志量不一样。

<!--lab:my-wal-->

### 9.3 页只写了一半怎么办

设存储设备不能保证整个 InnoDB 页原子写入，断电后旧页的一半和新页的一半混在一起，这叫撕裂页。重做往往需要在一个有效的页基础上继续。常见的 doublewrite 保护先在双写区域留下完整页副本，再把页写到正式位置。恢复发现目标页损坏时有机会先用有效副本修复，再应用 redo。它与 redo 解决的故障不同，也不能在整块磁盘丢失后替代备份。[双写缓冲区](https://dev.mysql.com/doc/refman/8.0/en/innodb-doublewrite-buffer.html)

| 观察到的风险 | 应检查什么 |
|---|---|
| 日志只在进程内存里 | 提交时是否写日志 |
| 日志在操作系统缓存里 | 是否同步到稳定介质 |
| 存储报告同步完成但断电会丢缓存 | 设备写缓存与掉电保护 |
| 同步完成但整台机器不可恢复 | 异地副本、备份与恢复演练 |

### 9.4 双 1 保护的范围

`innodb_flush_log_at_trx_commit` 管 InnoDB 提交相关 redo 的写与刷，`sync_binlog` 管 Server 二进制日志的同步频率。先假设 binlog 已启用，存储可信。

| redo 设置 | 提交时的典型动作 | 风险 |
|---|---|---|
| 1 | 每次提交要求日志写出并刷盘 | 持久性强，需承担同步成本 |
| 2 | 提交时写给操作系统，后台周期刷盘 | OS 崩溃或断电可能丢近期提交 |
| 0 | 主要依靠后台周期写和刷 | 进程崩溃也可能丢未写出的日志 |

后台常见周期约一秒，调度、配置和额外刷盘都会影响它，不能承诺“最多只丢一秒”。`sync_binlog=1` 要求每个二进制日志提交组同步，0 交给操作系统，较大正数按组计数。多个事务可以一起分担同步成本，所以双 1 不意味着从磁盘统计中能读到每笔事务恰好两个独立同步调用。[InnoDB 参数](https://dev.mysql.com/doc/refman/8.0/en/innodb-parameters.html)与[二进制日志参数](https://dev.mysql.com/doc/refman/8.0/en/replication-options-binary-log.html)

订单或支付系统通常先按强持久性要求设计，再从批量、缩短事务、组提交与设备延迟入手。若改成较弱设置，必须能回答允许丢哪些已答复成功的数据，如何从外部凭据重建，怎样核对漏单。双 1 仍然没有承诺任意异步副本已收到这笔订单。

### 9.5 两个日志凭什么同意同一个结果

若先让 InnoDB 不可撤销地提交，再写 binlog，中途崩溃会出现主库有单、从 binlog 重建的库没单。若反过来先留下完整 binlog，但引擎还没有把事务准备到可恢复状态，就可能向下游宣布一笔本机无法完成的修改。

MySQL 在普通 InnoDB 事务且开启 binlog 的情况下，用内部两阶段提交协调。执行期间就会产生 redo，事务的 binlog 事件也可先积累在事务缓存。下面按恢复所需的逻辑顺序画，忽略批量提交内部的流水安排。

```mermaid
sequenceDiagram
    participant C as 客户端
    participant S as Server
    participant I as InnoDB
    participant B as binlog
    C->>S: COMMIT
    S->>I: 准备事务
    I-->>S: 可恢复的准备状态
    S->>B: 写完整事务与XID
    B-->>S: 按策略同步
    S->>I: 完成提交
    I-->>S: 提交完成
    S-->>C: 成功回执
```

准备阶段的要点是引擎留下能继续提交、也能回滚的事务状态。裁决阶段由 Server 让事务以完整边界进入 binlog，再通知引擎完成。普通事务的 XID 可以把准备状态与日志中的完成事件关联起来。这里说的内部协调与应用显式发起的跨资源 XA 事务不同，不能拿这张表直接裁决一个外部协调器尚未决定的 XA 分支。

| 断电时确实可恢复的证据 | 重启后的方向 | 为什么 |
|---|---|---|
| 普通未提交修改，没有准备完成 | 撤销未完成事务 | 只有页变化不足以证明提交 |
| 引擎已准备，binlog 只有不完整尾部或无对应事务 | 回滚该准备事务 | 没有完整提交依据 |
| 引擎已准备，有匹配的完整持久 binlog 事务 | 完成提交 | 保持本地和可复制历史一致 |
| 已经完成提交，回执还在网络里 | 保留提交 | 客户端超时不会撤销已决定的事务 |

前提是正常崩溃恢复、相关文件完好且持久性配置满足假设。恢复时会识别有效日志尾部并收集事务标识。只看到某条行事件或在文件里搜到订单号，不能证明看到事务结束。参见 [Binary Log 中的崩溃恢复与 XID](https://dev.mysql.com/doc/refman/8.0/en/binary-log.html)。

<!--lab:my-xid-->

### 9.6 重启时先恢复页，再理解事务

把 redo 叫作“只重做已提交事务”会在这里遇到矛盾。一个页上可能同时有甲已提交的修改和乙未提交的修改，两者还可能依赖同一次页分裂。恢复需要把页结构推进到一致的可处理状态，里面可能包含未完成事务的痕迹。随后根据事务状态和提交证据处理准备事务，用 undo 回滚需要撤销的修改。部分回滚可以在后台继续，实例能接受连接时，访问相关行仍可能遇到等待。[InnoDB 恢复过程](https://dev.mysql.com/doc/refman/8.0/en/innodb-recovery.html)

**纸面演练。** 键盘起始 2。甲扣 1 并生成 106，已完成提交。乙随后扣 1，连对应订单都还没插入。磁盘页却已经写出 0，此时断电。问恢复完成后有几件，能否仅还原到旧备份的 2？

**解。** 正确答案为 1，且 106 存在。磁盘上的 0 含未完成乙的痕迹，需要用乙的 undo 恢复到 1。若磁盘仍为 2，也需要日志把甲补回来。直接回到 2 会丢掉甲。若问题换成操作员误删且已提交，崩溃恢复会忠实地保留删除。此时应在隔离环境恢复删除前的全量备份，按正确起点回放连续 binlog 到误操作之前的完整事务边界，核对差异并处理期间其他合法写入，再制定回补方案。[按时间点恢复](https://dev.mysql.com/doc/refman/8.0/en/point-in-time-recovery.html)

<!--lab:my-replay-->

#### 复原一笔误删，先在纸上划出两个坐标

把关机故障换成一次已经提交的误操作。源库有一份全备。备份之后有人付款，接着有人误删付款记录，又有人写入新数据。希望看到误删前一刻。先回答两个独立问题，备份已经包含哪些事务，目标又允许包含哪些事务？两者之差才是需要交给 mysqlbinlog 的区间。

```text
同一个日志文件中的教学位置，数字不代表实际事件大小
         480                 860                 1190              1510
          |---- 合法 T1 ------|---- 误删 T2 -------|---- 合法 T3 -----|
全备已含 ←|                  ↑
          从这里开始          在 T2 的第一个事件之前停止
```

取 [480,860)。若从 480 之前的部分事务开始，可能缺表映射或重复应用已有数据。若把终点定在 T2 的 DELETE 行事件前，其事务头可能已进入输出。应找整笔事务的起始事件，包括它的 GTID 或 Anonymous_Gtid 事件。若同一事务先改了正确的行再误删一行，按完整边界停止也会放弃该事务中正确的部分。需要另行核对业务意图，不能在解码文本里删掉一行就当成完整事务。

#### 实验环境与可验证的终点

本轮需要**两台完全隔离的空闲练习实例**，源端专供此次实验，无其他库的并发变更，目标端为空且不会向外复制、发消息或处理请求。两者均用 MySQL 8.0.26 以上的 8.0 客户端和服务器，GTID_MODE=OFF、ROW 日志、源端开启 binlog，演练中不轮转，使用可读的未加密日志归档副本。这样可以专注文件位置，不把带 GTID 的部分库导入误当成复制初始化。只有一台实例时按位置表和下文的状态表完成推演，绝不在原库导入回放。单靠换一个数据库名也无法隔离日志事件中已有的库名。

下面命令使用已配置好的 mysql 客户端登录路径 drill_src 和 drill_dst，分别指向练习源和空目标。先分别用 `mysql --login-path=drill_src` 和 `mysql --login-path=drill_dst` 登录并核实以下输出，保留两个 UUID。若相同、目标已有业务数据、源端不是单独的练习实例、日志不连续或权限不足，停止本轮。恢复时要有执行转储与二进制日志事件所需权限。

```sql
SELECT @@global.server_uuid,@@global.gtid_mode,@@global.log_bin,
       @@session.binlog_format,@@session.sql_log_bin,VERSION();
SHOW DATABASES;
```

在源端新建练习库。只复制一笔订单的数值作为恢复探针，不触碰 forge_shop。记录 701 对应一笔 19900 分的应收款。是否到账单独存放。

```sql
CREATE DATABASE replay_lab;
USE replay_lab;
CREATE TABLE receipts (
  id BIGINT PRIMARY KEY, expected_cent INT NOT NULL, paid_cent INT NOT NULL
) ENGINE=InnoDB;
INSERT INTO receipts VALUES (701,19900,0);
SHOW MASTER STATUS;
```

在空的演练工作目录用 PowerShell 执行。这里用 --result-file 避免把 SQL 交给终端文本重编码。每一步都检查退出码。保留原始转储、工具版本与文件校验值，不能仅凭文件非空判断成功。

```powershell
mysqldump --login-path=drill_src --single-transaction --source-data=2 --no-tablespaces --set-gtid-purged=OFF --databases replay_lab --result-file=base.sql
if ($LASTEXITCODE -ne 0) { throw 'dump failed' }
Select-String -Path base.sql -Pattern 'LOG_FILE|LOG_POS'
Get-FileHash -Algorithm SHA256 base.sql
```

在转储的注释中找到文件名和位置，记为 F、P。--source-data=2 把对应坐标写成注释，8.0.26 之前对应选项名为 --master-data。这里的 --single-transaction 依赖 InnoDB 一致性快照，配合取坐标仍可能在开始短暂取得全局读锁，需要相应权限。期间禁止并发修改表结构。转储结束后才随手查到的位置可能已经越过一批提交，不能替换转储里的 P。[mysqldump 选项与限制](https://dev.mysql.com/doc/refman/8.0/en/mysqldump.html)

#### 制造一次成功、一次误删和一次迟到的正确写入

源端仍在 replay_lab，逐段运行。每次 SHOW 都要保存文件名和 Position。这个命令名称针对 MySQL 8.0。

```sql
START TRANSACTION;
UPDATE receipts SET paid_cent=19900 WHERE id=701 AND paid_cent=0;
SELECT ROW_COUNT();
COMMIT;
SHOW MASTER STATUS;

START TRANSACTION;
DELETE FROM receipts WHERE id=701;
SELECT ROW_COUNT();
COMMIT;
SHOW MASTER STATUS;

INSERT INTO receipts VALUES (702,9800,0);
SHOW MASTER STATUS;
SELECT * FROM receipts;
```

两次影响行数都应为 1。记第一个 SHOW 给出的下一写入位置为 Q，后两次为 R、S。本轮确认源端自动提交开启且只有这一条写入流，文件名应始终为 F。若中途换文件，勿把新文件中的小位置拿来和旧文件相减。在真实事故中通常没有提前记录 Q，需要先按时间缩小搜索范围，按表映射、行主键和完整事务起止反查；同一秒可以有多次提交，时区也可能不同。[按事件位置恢复](https://dev.mysql.com/doc/refman/8.0/en/point-in-time-recovery-positions.html)

用覆盖至 S 的稳定归档在本地离线处理。下段变量由操作者输入真实文件和位置。先做可读解码版，按 `# at` 与 end_log_pos 校对。若归档尚未覆盖最后一个已知完整事务，先补齐归档。校验值应和归档清单相符。

```powershell
$logFile = Read-Host 'F 的归档文件路径'
[long]$startPos = Read-Host '全备起点 P'
[long]$stopPos = Read-Host '误删事务起点 Q'
[long]$endPos = Read-Host '末次提交后位置 S'
if ($startPos -lt 4 -or $startPos -ge $stopPos -or $stopPos -ge $endPos) { throw 'positions' }
Get-FileHash -Algorithm SHA256 $logFile
mysqlbinlog --verify-binlog-checksum --base64-output=DECODE-ROWS -vv --start-position=$startPos --stop-position=$endPos --result-file=inspect.txt $logFile
if ($LASTEXITCODE -ne 0) { throw 'decode failed' }
Select-String -Path inspect.txt -Pattern '^# at|end_log_pos|receipts|@1=|@3=|Xid|COMMIT'
```

先找到 701 的 UPDATE 和相应提交，再找到 701 的 DELETE。列号 @1 对应第一列 id，@3 对应第三列 paid_cent，实际能看到哪些前后值还受行镜像配置影响。向前找到 DELETE 所属事务的起点，应与 Q 一致。看到的最后 INSERT 属于 702。如果没有对应行事件，要查是否用了错误源、错误文件、会话没记日志或归档有缺口。确认后才生成第二份真正可回放的文件，保留默认的可执行事件编码。

```powershell
mysqlbinlog --verify-binlog-checksum --start-position=$startPos --stop-position=$stopPos --result-file=until_good.sql $logFile
if ($LASTEXITCODE -ne 0) { throw 'extract failed' }
mysql --login-path=drill_dst --execute="SELECT @@server_uuid; SHOW DATABASES"
```

以上最后一行直接使用服务器系统变量，执行前核对目标 UUID。若在不同平台使用脚本，先确认客户端在当前目录读取的是刚生成的文件。解码版里的行说明用于人读，不能当作回放文件。--stop-position 在遇到起始位置达到或超过指定位置的事件时停止。跨文件恢复要按归档顺序列出完整文件，在一次调用中把开始位置用于首文件、停止位置用于末文件，保留同一回放会话。[mysqlbinlog 位置与输出选项](https://dev.mysql.com/doc/refman/8.0/en/mysqlbinlog.html)

#### 还原分两关，每关都查一遍数据

重新核对目标是空的隔离实例，再在工作目录执行。这里的 source 是 mysql 客户端命令。遇到任何错误立即停止，不使用强制继续选项，检查客户端输出和退出码。重演从干净目标开始，不在半恢复的库里接着碰运气。

```powershell
mysql --login-path=drill_dst --execute="source base.sql"
if ($LASTEXITCODE -ne 0) { throw 'restore failed' }
mysql --login-path=drill_dst --execute="SELECT * FROM replay_lab.receipts ORDER BY id"
```

只应有 (701,19900,0)。确认后再导增量。

```powershell
mysql --login-path=drill_dst --execute="source until_good.sql"
if ($LASTEXITCODE -ne 0) { throw 'replay failed' }
mysql --login-path=drill_dst --execute="SELECT * FROM replay_lab.receipts ORDER BY id"
```

| 恢复截止点 | 可见编号 | 已收分数合计 | 判断 |
|---|---|---:|---|
| P | 701 | 0 | 仅全备 |
| Q | 701 | 19900 | 命中误删前目标 |
| R | 空 | SUM 为 NULL | 多放了误删 |
| S | 702 | 0 | 与事故后源端相同 |

P、Q、S 都只有一行，单独验行数毫无区分力。Q 满足历史查询，却缺少 S 里合法的新单 702。假如业务要的是“今天的正确账本”，本例还需在隔离环境核实 702 没有依赖被删的 701，再把已确认的合法变化合入候选结果，期望两行，应收 29700 分、已收 19900 分。真实系统另有库存、支付和发货依赖，不能简单跳过一个事务就把余下日志全部无条件写回在线库。

最后计时。假设从故障到发现用 4 分钟，准备隔离实例用 6 分钟，加载全量 22 分钟，回放 8 分钟，核验与恢复入口 5 分钟，串行共 45 分钟。若约定 30 分钟恢复服务，哪怕把回放变成零仍需 37 分钟，优先压缩准备与全量加载。若源盘全损时异地最后可验证提交在 10:02，事故发生在 10:07，潜在缺口为 5 分钟，实际丢失笔数还要查该区间的写入凭据。恢复花多久与能恢复到多近，是两份不同的验收记录。

### 9.7 从主库到副本有三段路

```mermaid
flowchart LR
    %% narrow: TD
    A[主库提交] --> B[源端日志]
    B -->|传输| C[副本接收]
    C --> D[中继日志]
    D -->|调度| E[应用线程]
    E -->|提交| F[副本可见]
```

复制消费 binlog。STATEMENT 记录语句，体积有时较小，但带不确定性或依赖环境的语句需要特别处理。ROW 记录行变化，一条大范围更新可能产生很多事件，通常更容易让下游得到确定的行修改。MIXED 会在需要时切换。ROW 所含前后列还受行镜像配置影响，设计变更订阅前要核实能否得到所需旧值。不要假设日志总有原始 SQL 或全列历史。

异步复制时，源端返回成功不要求接收线程已经收到。半同步可要求至少一定数量的副本确认已接收并持久记录相关事件，存在等待点和超时退化策略，仍不能据此断言应用线程已提交。[复制实现](https://dev.mysql.com/doc/refman/8.0/en/replication-implementation.html)与[半同步复制](https://dev.mysql.com/doc/refman/8.0/en/replication-semisync.html)

在具备权限的真实副本上才有下面的观察对象，独立实例返回空结果很正常：

```sql
SHOW REPLICA STATUS;
SELECT CHANNEL_NAME,WORKER_ID,SERVICE_STATE,
       LAST_ERROR_NUMBER,LAST_ERROR_MESSAGE
FROM performance_schema.replication_applier_status_by_worker;
```

先查是否连对实例和通道，再检查接收与应用线程的运行状态、最近错误。启用 GTID 时，比较源端已执行集合、接收集合、执行集合中**目标事务**的位置。不能把两个不同日志文件的字节偏移直接相减，也不能把其他来源的 GTID 当成本通道待应用量。

| 观察 | 优先检查 | 应对方向 |
|---|---|---|
| 源端有，副本迟迟没收到 | 网络、接收线程、源端日志可用性 | 先恢复传输，确认日志未被清理 |
| 已接收，未执行，积压扩大 | 大事务、热点依赖、锁等待、磁盘 | 定位工作线程和阻塞者 |
| 已执行，应用仍读空 | 旧快照、错误路由、缓存、过滤规则 | 核对实例、事务边界和实际查询 |

`Seconds_Behind_Source` 是估计信号。网络很慢时，应用线程可能追平了一个本身就落后的接收线程，显示 0 仍可能缺订单。[SHOW REPLICA STATUS 字段解释](https://dev.mysql.com/doc/refman/8.0/en/show-replica-status.html)

<!--lab:my-lag-->

### 9.8 如何让顾客下单后立即看见

最直接的是下单返回订单号和已知状态，随后的详情请求路由主库，用新事务读。若只固定“写后两秒读主”，超过两秒的延迟仍会暴露问题。更精确的方案需要获取本次提交的 GTID 凭据，并在选中的副本等待该事务已执行，再建立读取快照。

```sql
-- 仅作函数语义练习，在启用 GTID 的实例取本机已执行集合
SET @seen=@@GLOBAL.gtid_executed;
SELECT WAIT_FOR_EXECUTED_GTID_SET(@seen,1) AS wait_result;
```

本机等待自己已经执行的集合通常立即返回 0，超时返回 1。它验证函数语义，不能模拟跨机延迟。生产中用本次成功提交对应的凭据，避免把全局无关事务一起带上。等到后仍需在同一目标实例开启新的读取视图，超时回主或返回处理中。若提交回执丢失，客户端连凭据都可能没有，此时依赖第 5 章请求键。[GTID 等待函数](https://dev.mysql.com/doc/refman/8.0/en/gtid-functions.html)

**练习。** 源端已经有完整提交证据，客户端超时，异步副本没有 106。立刻把该副本提升并用新请求号重下，能保证只卖一次吗？

**解。** 不能。旧主库可能已经产生可发货事实，落后的新主库却没有原唯一键记录。先隔离旧写入口，确认候选副本的事务集合和缺口，依故障恢复目标选择补齐或进入人工核对。对照支付、库存和发货事件找回缺失事实。唯一键只在能看到同一份权威历史的范围内有效。

### 9.9 给一次计划切换签字之前

假设主库 P 要停机维护，候选副本 R 仍然在线。要求已经答复成功的写入全部保留，切换期间至多一台接受业务写入。这里使用开启 GTID 的单源、无过滤、无额外本地写入的传统异步复制拓扑，与上一节按文件位置恢复的环境分开。先把切换拆成三个可以分别失败的判断。

1. P 此后还会不会产生没纳入交接范围的新提交？
2. 截至交接点的事务，R 是否已经全部执行？它自己有没有来源不明的提交？
3. 应用通过真实入口看到的数据是否正确，旧连接是否仍能写回 P？

#### 先用常量把集合差算对

一个来源最后发到 108。副本也报告出现过 108，却缺少 105。另有一个不在预期拓扑内的来源写过 1。只看最大号、收到的最后一个事件或已执行事务个数，哪一种能查出两个问题？

```sql
SET @p='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
SET @other='bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb';
SET @cutover=CONCAT(@p,':1-108');
SET @candidate=CONCAT(@p,':1-104:106-108,',@other,':1');
SELECT GTID_SUBSET(@cutover,@candidate) AS ready,
       GTID_SUBTRACT(@cutover,@candidate) AS missing_on_r,
       GTID_SUBTRACT(@candidate,@cutover) AS extra_on_r;
SET @candidate=CONCAT(@p,':1-108,',@other,':1');
SELECT GTID_SUBSET(@cutover,@candidate) AS ready,
       GTID_SUBTRACT(@candidate,@cutover) AS still_extra;
```

第一次 ready=0，缺口是 a 来源的 105，多出 b 来源的 1。两份集合都有 108 个成员。第二次 ready=1，b 的 1 仍然存在。这里 105 是事务序号，与订单 105 没有映射关系。真实拓扑可能经历过历史切换，有多个合法来源，需要按来源核对基线，不能把所有不同 UUID 都当作错误。GTID 可能对应空事务，过滤也可能使业务行没有应用。集合是执行历史证据，还需要行级验证。[GTID 集合函数](https://dev.mysql.com/doc/refman/8.0/en/gtid-functions.html)

#### 在最后一次取样之前停写

```text
错误时序    取 P 集合到 108 → P 接受 109 → R 追至 108 → 打开 R
                                                       漏 109
正确时序    停止新写 → 排空已入场事务 → 固定 P 集合 → 等 R → 比数据
                       持续隔离旧主写入 ──────────────────→ 开 R
```

仅下掉入口流量还不够。连接池旧连接、定时任务、后台补单和管理员脚本可能继续写。先由运维控制面建立可验证的写屏障，排空在途事务，保留复制所需通路。若用只读设置辅助，核对 read_only 和 super_read_only 的适用账号与例外；复制线程仍可应用，旧主网络恢复后也不能自行重新获得写权。[只读变量说明](https://dev.mysql.com/doc/refman/8.0/en/server-system-variables.html#sysvar_super_read_only)

在 P、R 各通过直连执行下列观察。保存 UUID 与完整文本，避免 GUI 截断。P 的最后已执行集合记作 G。R 另跑 7.7 的通道与 worker 检查，不允许忽略应用错误继续切。

```sql
SELECT @@global.server_uuid AS host_id,@@global.gtid_mode AS mode_now,
       @@global.read_only AS ro,@@global.super_read_only AS strong_ro,
       @@global.gtid_executed AS executed_here;
```

在 R 的专用连接将 @goal 设置成实际复制过来的 G。下句示例值只供练习替换，不能从 R 自己重新取一个集合填进去。会话变量不跨机器传播。

```sql
SET @goal='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa:1-108';
SELECT WAIT_FOR_EXECUTED_GTID_SET(@goal,5) AS caught_up;
SELECT GTID_SUBTRACT(@goal,@@global.gtid_executed) AS missing,
       GTID_SUBTRACT(@@global.gtid_executed,@goal) AS unexpected;
```

返回 1 表示五秒内未等到，暂停切换。先区分缺的 GTID 尚未接收、已接收但工作线程等待锁、应用线程因错误停止。若日志已从所有可用来源清除，继续等待不能补出缺口。返回 0 也要解释反向差集。若本次允许停写 20 秒，入口排空用 8 秒，核验至少需 6 秒，留给追赶和切路由的时间一共只有 6 秒。超预算且 R 尚未开放业务写入时，可在确认没有第二写源的前提下按预案恢复 P。R 已写入后要重新建立反向交接点。

#### 用一笔状态变化检测读错实例

保留写屏障，在两端各开全新连接读取下列截面。用本课原始五单作为验算尺。实际切换应按同一截止点分批比较关键明细，这里的三行只教读法。

```sql
SELECT s.sku,s.available,s.ver,COUNT(o.id) AS num_orders,
       SUM(CASE WHEN o.status='PAID' THEN o.qty*o.price_cent ELSE 0 END) AS paid,
       SUM(CASE WHEN o.status IN ('PAID','NEW') THEN o.qty ELSE 0 END) AS held
FROM stock s LEFT JOIN orders o ON o.sku=s.sku
GROUP BY s.sku,s.available,s.ver ORDER BY s.sku;
SELECT id,user_id,HEX(request_id),sku,qty,price_cent,status,created_at,paid_at
FROM orders ORDER BY id;
```

第一张表应为 (10,2,0,4,57700,4)、(20,3,0,1,0,2)、(30,4,0,0,0,0)。假设一边把 101 改成 NEW、105 改成 PAID，并对应调整支付时间，四个数字库存、订单数、已收分数、占用全不动。第二张表逐键才能发现付款记到了另一张订单。再对照独立支付流水，不能仅靠两台机器复制了同一个错误来判对。

在已完成受控提升、旧主持续隔离且只有测试流量的练习拓扑，预先准备一张两端都有的专用探针表，结构为 `CREATE TABLE cut_probe (run_id BIGINT PRIMARY KEY,writer_uuid CHAR(36) NOT NULL) ENGINE=InnoDB;`。建表应在停写取 G 之前完成。提升后通过真正的业务写入口在同一连接执行，确保此前没有 9001，使用 ROW 日志。

```sql
START TRANSACTION;
INSERT INTO cut_probe VALUES (9001,@@global.server_uuid);
COMMIT;
SELECT @@global.server_uuid,writer_uuid FROM cut_probe WHERE run_id=9001;
```

两列应都指向新主 R。断开连接，分别经新借出的写连接、要求强读的详情入口及普通读入口查询同一行并记录实际服务器 UUID。强读应立即找到，异步读可测到晚于提交的可见时刻。普通副本查询的第一列可以是副本 UUID，第二列仍要指向 R。若旧连接还能把写入送回 P，即使新连接全对也不能放量。保留这笔新提交作为反向同步验收点，核实下游跟随了正确来源、错误为空、重接入的旧主作为副本也能看到它，之后才处理练习数据。

非计划故障时若 P 已无法读取，就没有可信的最后 G。候选副本之间能互相证明谁包含谁，却无法证明故障前最后一个成功答复已经离开 P。若两个候选集合互不包含，先留存各自日志并检查分叉。不能用最大 GTID、时间戳或机器票数替业务决定允许损失多少交易。

## 10. SQL 优化

### 10.1 先给慢查询排队

客服说订单列表慢。先问是所有用户都慢，还是少数大客户翻到后面才慢。一次耗时很长可能是锁等待，短查询每秒执行几千次也可能吃掉大部分数据库时间。把入口请求、连接等待、数据库执行、结果传输分开以后，才知道该改 SQL、缩小返回值，还是处理阻塞。

```sql
SELECT DIGEST_TEXT,COUNT_STAR,
       ROUND(SUM_TIMER_WAIT/1000000000000,3) AS total_s,
       ROUND(AVG_TIMER_WAIT/1000000000,3) AS avg_ms,
       SUM_ROWS_EXAMINED,SUM_ROWS_SENT,
       SUM_CREATED_TMP_DISK_TABLES
FROM performance_schema.events_statements_summary_by_digest
WHERE SCHEMA_NAME='forge_shop'
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 10;
```

摘要把结构相同而参数不同的语句归在一起，计时列按皮秒换算。若没有记录，先查采集是否启用、当前库是否正确。总耗时靠前的语句可能只是执行次数多。对固定窗口做两次快照，用总耗时差除以次数差得到窗口均值，不能直接把两次累计均值相减。摘要还可能把最热门的用户和大量普通用户混在一起，保留脱敏后的参数分布和慢日志样本。[语句摘要表](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-statement-summary-tables.html)

例如接口甲执行十万次，平均 2 ms，共占 200 秒语句时间。乙执行一百次，平均 500 ms，共占 50 秒。若目标是减数据库总负载，甲值得优先看。若乙是付款确认且频频超时，就要先保支付路径。总语句时间是各次相加，可以超过观察窗口的墙钟时间，因为请求并发执行。

<!--lab:my-slow-->

### 10.2 造一组能验算的偏斜数据

以下代码在同一个空闲连接执行，需创建临时表权限。用四组十进制数字构造 0 到 9999，避免依赖随机数、系统表行数或递归深度。临时表关闭连接即消失。要重跑可换一个新连接并重新 USE。它简化了字段，保留列表需要的索引顺序，不影响业务基线。

```sql
CREATE TEMPORARY TABLE feed_test (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  created_at DATETIME NOT NULL,
  status VARCHAR(12) NOT NULL,
  price_cent INT NOT NULL,
  note VARCHAR(200) NOT NULL,
  KEY ix_time(user_id,created_at,id,status)
) ENGINE=InnoDB;

INSERT INTO feed_test(id,user_id,created_at,status,price_cent,note)
WITH digits AS (
 SELECT 0 AS d UNION ALL SELECT 1 UNION ALL SELECT 2
 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5
 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8
 UNION ALL SELECT 9
), seq AS (
 SELECT a.d+10*b.d+100*c.d+1000*e.d AS n
 FROM digits a CROSS JOIN digits b
 CROSS JOIN digits c CROSS JOIN digits e
)
SELECT n+1,IF(n<8000,7,8+MOD(n,100)),
       DATE_ADD('2026-05-01 00:00:00',INTERVAL n SECOND),
       IF(MOD(n,100)=0,'NEW','PAID'),
       1000+MOD(n,50),REPEAT('x',120)
FROM seq;

SELECT COUNT(*) AS total_rows, SUM(user_id=7) AS hot_rows,
       SUM(user_id=7 AND status='NEW') AS hot_new
FROM feed_test;
SELECT user_id,COUNT(*) AS cnt,SUM(status='NEW') AS pending
FROM feed_test WHERE user_id IN (7,8,9) GROUP BY user_id ORDER BY user_id;
```

校验应为 10000、8000、80。7 的待支付比例是百分之一。8 有 20 张，全部 NEW，9 也有 20 张，却没有一张 NEW。这是有意引入的相关性。若优化器只知道全表 NEW 占百分之一，再假设状态与用户独立，就很难同时估准 8 和 9。后面要分别代入三种用户。

### 10.3 从一个计划里读出四个动作

```sql
EXPLAIN FORMAT=TRADITIONAL
SELECT id,created_at,price_cent FROM feed_test
WHERE user_id=7 AND status='NEW'
ORDER BY created_at DESC,id DESC LIMIT 20;

EXPLAIN ANALYZE
SELECT id,created_at,price_cent FROM feed_test
WHERE user_id=7 AND status='NEW'
ORDER BY created_at DESC,id DESC LIMIT 20;
```

第一句是计划估算，第二句会真正执行查询并给出迭代器统计。对未知代价的查询先用普通 EXPLAIN，再在隔离环境试实跑。下面是读图顺序，实际树可能多出排序、过滤或改用全表扫描。

```mermaid
flowchart BT
    A[按用户定位] --> B[按时间反扫]
    B --> C[检查状态]
    C --> D[取所需列]
    D --> E[凑满20条停止]
```

| 计划字段 | 读法 | 容易误判的地方 |
|---|---|---|
| possible_keys / key | 可能用于定位的索引与最终选项 | 能用的索引不一定便宜 |
| type | ALL 全表、index 整索引、range 区间、ref 非唯一匹配、eq_ref 每外行至多一条唯一匹配、const 常量定位 | index 也可能从头扫到尾 |
| key_len / ref | 定位所用键部分的最大字节线索及比较来源 | 可空标志、变长开销、字符集都会影响长度 |
| rows / filtered | 每次访问估计检查行数及经条件保留的百分比 | 不能当成已经发生的扫描数 |
| Extra | 覆盖、下推、剩余过滤、额外排序、临时表等 | filesort 不等于一定写磁盘 |

`Using where` 说明还有条件过滤，可能与其他提示同时出现。`Using temporary` 表示需要临时结构，先检查分组、去重和排序的输入规模。额外排序几十条可能比按一个低效的有序索引扫描几万条便宜。完整字段以 [EXPLAIN 输出说明](https://dev.mysql.com/doc/refman/8.0/en/explain-output.html) 为准。

读树时先从最深的取数节点往上看数据怎样变少，再从最上面的 LIMIT 往下想父节点要多少条才停止。`actual time=a..b` 表示每轮到首行、到完成的平均毫秒时间，父节点包含对子节点的调用耗时。不要把每层的 b 加起来。`rows` 与 `loops` 结合读，多轮时平均每轮返回行数乘循环次数，近似该节点累计输出量。下推到引擎内部丢掉的条目未必出现在上层节点计数中。

<!--lab:my-explain-->

### 10.4 手算提前停止之前要经过多少条

7 的最高编号是 8000，对应 n=7999。第一张 NEW 的 n=7900，编号 7901。下一张 7801，依此类推。第 20 张为 `7901-19×100=6001`。若从用户段末端逐条倒扫到这里，逻辑上要经过 `8000-6001+1=2000` 个候选条目。即使 ICP 把大多数回表省掉，条件仍需判断。

现在加一棵树，重新测量：

```sql
ALTER TABLE feed_test ADD INDEX ix_state(user_id,status,created_at,id);

EXPLAIN ANALYZE
SELECT id,created_at,price_cent FROM feed_test FORCE INDEX(ix_state)
WHERE user_id=7 AND status='NEW'
ORDER BY created_at DESC,id DESC LIMIT 20;

EXPLAIN ANALYZE
SELECT id,created_at,price_cent FROM feed_test FORCE INDEX(ix_time)
WHERE user_id=7 AND status='NEW'
ORDER BY created_at DESC,id DESC LIMIT 20;

SELECT id FROM feed_test WHERE user_id=7 AND status='NEW'
ORDER BY created_at DESC,id DESC LIMIT 20;
```

新树能直接定位到 (7,NEW) 段的尾部，再倒取 20 条。价格仍要回表。去掉 price_cent 再测覆盖。最后把 FORCE INDEX 去掉，看优化器自行选择哪条路径。用同样的 SELECT 分别指定两棵树，核对所有返回编号和顺序，不能只看耗时。2000 与 20 是上述两种顺序扫描模型的候选数，不能把它们写成实测加速 100 倍。

再将用户换成 8、9。8 的两条路径最多面对原来那 20 条，9 的状态区间为空。若去掉状态条件查询用户全部订单，新树在用户内先按状态分段，不能自然给出跨状态的时间倒序。一个索引替换另一个索引之前，要看两种接口的负载占比。

如果实际选择和推算不符，先问表是否太小、统计是否过旧、投影是否太宽、返回比例是否太高。对持久表可在合适的维护窗口评估 `ANALYZE TABLE` 刷新统计。单列直方图能提供分布信息，但无法完整表示本例用户和状态之间的相关性。不要把生产强制索引当作永久结论，业务分布变化后需要再评估。

#### 把统计误差从访问路径里剥出来

先把“计划错了”拆成一个可量的问题。设查询分两步，先找用户，再判断 NEW。猜测用户 8 有 20 行且每行有全店平均的 1% 概率为 NEW，则预计输出 0.2 行。实际是 20，差 100 倍。对用户 9 同样算得 0.2，实际 0，不能再用实际值当分母算倍数。先把分组计数当成真值表。

```sql
SELECT user_id,COUNT(*) AS n,
       SUM(status='NEW') AS actual_new,
       COUNT(*)*0.01 AS independent_guess,
       ROUND(AVG(status='NEW'),4) AS conditional_rate
FROM feed_test WHERE user_id IN (7,8,9)
GROUP BY user_id ORDER BY user_id;
```

```text
用户     总行数    真值    按全店比例猜测    本用户比例
7        8000       80           80.00          0.01
8          20       20            0.20          1.00
9          20        0            0.20          0.00
```

原因可以从造数式直接推出。对于 n≥8000 的订单，用户号等于 8 加 n 除以 100 的余数。余数为 0 恰好也是 NEW 的定义。故知道用户号是 8，状态就已经确定。即使两张单列频率表都精确无误，相乘也恢复不了这个条件。0.2 是独立性假设的纸面预测，真正的 MySQL 还会用索引探测、统计和其他规则，不能把 0.2 填进“实际计划”一栏。

#### 做一组可撤销的直方图对照

不在原有临时表上做统计实验。保持创建 feed_test 的连接，另建一张可丢弃的持久练习表。初始只有用户索引，status 故意无索引。若没有建表或分析权限，先完成上面的真值计算。

```sql
CREATE TABLE distribution_lab (
 id BIGINT PRIMARY KEY,user_id BIGINT NOT NULL,
 status VARCHAR(12) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 KEY by_user(user_id)
) ENGINE=InnoDB;
INSERT INTO distribution_lab
SELECT id,user_id,status FROM feed_test;
ANALYZE TABLE distribution_lab;
EXPLAIN FORMAT=JSON SELECT id FROM distribution_lab WHERE status='NEW';
EXPLAIN ANALYZE SELECT id FROM distribution_lab WHERE status='NEW';
EXPLAIN ANALYZE SELECT id FROM distribution_lab WHERE user_id=8 AND status='NEW';
EXPLAIN ANALYZE SELECT id FROM distribution_lab WHERE user_id=9 AND status='NEW';
```

第一组没有 LIMIT，也没有对结果再做 COUNT，方便直接在过滤节点看到实际输出 100。若顶层换成 COUNT(*)，根节点无论下层有多少条都可能只交出一行。给每个查询记四个值，访问节点估计输出、过滤后估计输出、实际访问节点输出和实际过滤后输出。节点若合并则注明无法单独观测。比较两个计划时先核实节点覆盖的是同一段工作。

```sql
ANALYZE TABLE distribution_lab UPDATE HISTOGRAM ON status WITH 8 BUCKETS;
SELECT JSON_UNQUOTE(JSON_EXTRACT(histogram,'$."histogram-type"')) AS kind,
       JSON_EXTRACT(histogram,'$."sampling-rate"') AS sample_rate,
       JSON_LENGTH(JSON_EXTRACT(histogram,'$.buckets')) AS n_buckets,
       JSON_EXTRACT(histogram,'$.buckets') AS bounds_and_frequency
FROM information_schema.column_statistics
WHERE schema_name='forge_shop' AND table_name='distribution_lab'
  AND column_name='status';
```

先看 ANALYZE 的结果消息，再看元数据。8 是桶数预算，只有两个不同值时通常会得到 singleton 的两个桶。桶中频率是累计量。按 ascii_bin 顺序 NEW 在 PAID 前，若全量采样，第一桶累计约 0.01，第二桶累计约 1。第二类占比用 `1−0.01=0.99`，不能把两桶相加。字符串边界在 JSON 中可能有编码表示，先用 GROUP BY 核对顺序与频率。若采样率小于 1，记录取样偏差，不能把手算频率冒充存储值。[直方图字段与使用条件](https://dev.mysql.com/doc/refman/8.0/en/optimizer-statistics.html)和[统计信息表](https://dev.mysql.com/doc/refman/8.0/en/information-schema-column-statistics-table.html)

原样重跑前面四条 EXPLAIN。全表条件估算可能更接近 100，但单列直方图没有提供“属于 8 的那 20 行全是 NEW”的证据。还可能出现估算改善而访问路径仍全扫，这并不奇怪，表上仍然没有按状态找起点的树。再改变一个变量。

```sql
ALTER TABLE distribution_lab ADD INDEX by_pair(user_id,status);
EXPLAIN ANALYZE SELECT id FROM distribution_lab WHERE user_id=8 AND status='NEW';
EXPLAIN ANALYZE SELECT id FROM distribution_lab WHERE user_id=9 AND status='NEW';
EXPLAIN ANALYZE SELECT id FROM distribution_lab IGNORE INDEX(by_pair)
WHERE user_id=9 AND status='NEW';
```

若走 by_pair，8 的目标段包含 20 项，9 的目标段没有项，访问本身就能区分两者。对比忽略新索引的计划，若只按用户定位，会拿到 9 的 20 行再全部舍弃。优化器对能做范围估计的条件可能优先用范围估计，不能将新路径的所有收益归给直方图。再做一项分布漂移试验。

```sql
UPDATE distribution_lab SET status='NEW' WHERE id<=4000;
SELECT COUNT(*) AS n,SUM(status='NEW') AS pending FROM distribution_lab;
ANALYZE TABLE distribution_lab UPDATE HISTOGRAM ON status WITH 8 BUCKETS;
ANALYZE TABLE distribution_lab DROP HISTOGRAM ON status;
DROP TABLE distribution_lab;
```

刷新前先停在 SELECT，重复元数据查询，比较旧桶和现状。前四千行已有 40 张 NEW，净增加 3960，结果是 10000、4060。刷新后再查应接近 40.6%，最后才删除直方图和表。在这里的 8.0 手工维护实验里，普通更新后不能假设直方图已经反映最新分布。区分普通 ANALYZE 的索引统计与显式 UPDATE HISTOGRAM，线上还要评估采样开销、锁和计划变化。[ANALYZE TABLE](https://dev.mysql.com/doc/refman/8.0/en/analyze-table.html)

#### 用户比例没变，为什么第一屏仍会突然变慢

把 7 的 80 张待付单全搬到最旧的 80 个编号，或全搬到最新的 80 个编号。保持总行数、状态分布和用户分布不变。沿时间倒序取 20 张，前一种布局扫描 8000 到 61，共 7940 条；后一种布局扫描 8000 到 7981，共 20 条。先对截取的页面求最小编号来确定第 20 个命中的边界，再去测计划。

```sql
START TRANSACTION;
UPDATE feed_test SET status=IF(id<=80,'NEW','PAID') WHERE user_id=7;
SELECT COUNT(*) AS k,MIN(id) AS last_hit FROM (
 SELECT id FROM feed_test WHERE user_id=7 AND status='NEW'
 ORDER BY created_at DESC,id DESC LIMIT 20
) AS top_page;
EXPLAIN ANALYZE SELECT id FROM feed_test FORCE INDEX(ix_time)
WHERE user_id=7 AND status='NEW' ORDER BY created_at DESC,id DESC LIMIT 20;
UPDATE feed_test SET status=IF(id>7920,'NEW','PAID') WHERE user_id=7;
SELECT COUNT(*) AS k,MIN(id) AS last_hit FROM (
 SELECT id FROM feed_test WHERE user_id=7 AND status='NEW'
 ORDER BY created_at DESC,id DESC LIMIT 20
) AS top_page;
EXPLAIN ANALYZE SELECT id FROM feed_test FORCE INDEX(ix_time)
WHERE user_id=7 AND status='NEW' ORDER BY created_at DESC,id DESC LIMIT 20;
ROLLBACK;
SELECT MAX(id),COUNT(*) FROM feed_test WHERE user_id=7 AND status='NEW';
```

两组分别得到 (20,61)、(20,7981)，回滚后为 (7901,80)。这里 MIN(id) 能代表最后命中，完全依赖本练习 id 与时间严格同序。它不能推广到真实订单。若把两次提示都换成 ix_state，两个分布都可以直接在目标状态段取 20 项。这个对照解释了为什么压测还要保留状态随时间的聚集方式，也说明单看平均选择率会低估冷启动或积压清理期间的尾延迟。

### 10.5 连接放大的代价藏在 loops 里

```sql
EXPLAIN ANALYZE
SELECT o.id,s.title,o.qty FROM orders o
JOIN stock s ON s.sku=o.sku
WHERE o.user_id=7 AND o.status='NEW';
```

结果应对应 102 的鼠标两件和 105 的键盘一件。若先筛订单，再按库存主键逐条查，内层最多每次命中一行。五行小表可能选其他计划。假设换成一份实际报告，外层返回 3000 条，内层每轮平均检查 40 条、输出 2 条，内层总检查约 12 万，输出约 6000。若只看“每轮两条”，就会放过大的重复工作量。

内层没有合适索引时，可以研究连接列的类型、排序规则和可用索引，也要看是否采用哈希连接。若外层本来只要最新 20 单且连接不会改变哪些订单入选，可以先取这一页再关联商品。倘若过滤条件包含商品标题，先 LIMIT 再筛商品就可能漏掉本应进入前 20 的订单。调整执行次序之前先证明语义等价。

Java 循环里的 N+1 也要算。先查 20 张订单，再为每张查一次商品，会有 21 次应用往返，单条都快也能拖慢接口。可按去重 SKU 批量查一次再映射，或直接连接。多次 SELECT 若要求同一时点，还要处理第 6 章的快照问题。

### 10.6 翻到很后面时，数据库在丢弃什么

```sql
SELECT id,created_at,note FROM feed_test WHERE user_id=7
ORDER BY created_at DESC,id DESC LIMIT 6000,20;
```

用户 7 的倒序编号从 8000 开始，第 6001 条是 2000，最后返回 1981。在有序路径上也要跨过前 6000 条。若请求的是第十万行之后的 20 条，访问成本会随偏移量增长。

一种改法是延迟关联，先从窄索引确定这一页的主键，最后才取宽列。下面使用持久表 orders 演示，避免同一临时表在一条语句里被多次引用的限制。

```sql
SELECT o.id,o.created_at,o.price_cent,o.qty
FROM (
  SELECT id,created_at FROM orders
  WHERE user_id=7 ORDER BY created_at DESC,id DESC LIMIT 2,2
) AS page_ids
JOIN orders o ON o.id=page_ids.id
ORDER BY page_ids.created_at DESC,page_ids.id DESC;
```

得到 102、101。外层还要写 ORDER BY，内层排序用于决定成员，不保证连接后的输出顺序。该方法省去许多宽行读取，跳过偏移的工作仍然存在。

<!--lab:my-paging-->

连续翻页更适合记录上一页最后一行的排序值。假设第一页只返回 105：

```sql
SELECT id,created_at FROM orders
WHERE user_id=7 AND (
  created_at<'2026-05-03 08:00:00'
  OR (created_at='2026-05-03 08:00:00' AND id<105)
)
ORDER BY created_at DESC,id DESC LIMIT 2;
```

下一页是 104、102。只写时间小于会跳过 104，只写小于等于又会重复 105。只有按主键单独排序时，`WHERE id>上页末号 ORDER BY id LIMIT 20` 才能直接表达前进方向。游标要同时保留微秒精度、排序方向、用户和筛选条件，并校验它属于本次查询。[LIMIT 优化](https://dev.mysql.com/doc/refman/8.0/en/limit-optimization.html)与[排序优化](https://dev.mysql.com/doc/refman/8.0/en/order-by-optimization.html)

若用户看完第一页后插入一张更晚的订单，偏移分页会把原有记录推到下一页，出现重复。游标让更晚的订单留在边界之前，适合向下浏览。若排序列本身会更新，记录仍可能跨过边界。要求精确导出时要另用一致性快照或预先固定结果集。

<!--lab:my-cursor-->

### 10.7 统计总数值不值得

```sql
SELECT COUNT(*),COUNT(1),COUNT(paid_at),COUNT(DISTINCT user_id)
FROM orders;
```

答案是 5、5、2、2。COUNT(*) 统计可见行，COUNT(1) 的常量始终非空，COUNT(paid_at) 只统计非空支付时间。InnoDB 在不同事务中可能同时有不同的可见行数，不能用一个全局计数满足精确查询。对无额外条件的简单 COUNT(*)，优化器通常倾向遍历较小的可用二级索引，没有时可扫描聚簇索引。带 WHERE 要重新看访问路径。[聚合函数语义](https://dev.mysql.com/doc/refman/8.0/en/aggregate-functions.html)

MyISAM 对单表、无过滤的简单行数查询可以利用保存的准确计数。换成带条件的统计，仍要判断哪些记录符合条件。不要为一个总数按钮放弃订单与库存需要的事务能力。

**练习。** 产品只想显示“下一页”按钮。列表每次查 20 条，总数查询却要数完几十万条。保留哪条查询？怎样验证优化没改答案？

**解。** 按相同筛选和稳定排序尝试取 21 条。若有第 21 条，显示按钮，返回前 20 条，游标取第 20 条。拿第 21 条当游标会把它跳过去。用 0、19、20、21 条以及相同时间边界的数据核对，再记录扫描量、返回量、首行时间、总耗时及并发下的尾延迟。如果产品还要求“共几页”，要单独谈精确计数的新鲜度和成本。最后关闭实验连接或执行 `DROP TEMPORARY TABLE feed_test;`。

## 11. 分库分表

### 11.1 别让行数替你做决定

活动前有人提议“订单到两千万行就分库”。第 4 章已经算过，某些记录宽度下，三层树就可能容纳这个量级。平时按主键读一行，压力可能很小。反过来，即使只有一百条商品记录，十万个请求都抢最后一件，单行排他更新仍要排队。先定位到底是数据放不下、写不动、查不快，还是一个热点串行点。

做一次容量预算。假设每天新增 20 万单，在线留 365 天，平均每单连同索引按 800 字节估算。一年 7300 万单，占 584 亿字节，约 58.4 GB，折合约 54.4 GiB。一主两副本存三份就是约 175.2 GB，另算日志、临时空间、备份和在线变更余量。要用本系统实际增量修正 800 字节，订单明细、支付流水也要单算。平均每秒新增约 2.31 单，不代表促销的峰值只有三单。

| 证据 | 可以先尝试的办法 | 仍需验证 |
|---|---|---|
| 热数据很小，大部分是多年历史 | 归档、冷热分离 | 售后能否查回旧单 |
| 列表读放大，主库写有余量 | 优化索引、读副本 | 写后读一致性 |
| 大字段很少使用 | 详情单独存表 | 多一次关联与事务边界 |
| 峰值写和恢复时间已超过单实例预算 | 按业务键水平分片 | 路由、热点、迁移与跨库事务 |
| 单一 SKU 行等待 | 限流、排队或拆分配额 | 全局配额守恒、回收与重试 |

分区表由同一实例管理，按时间分区在条件允许时可以裁剪历史范围，适合某些生命周期管理问题。它不会自动把写负载分散到多台主机。尤其要注意 MySQL 8.0 的[分区键与唯一键限制](https://dev.mysql.com/doc/refman/8.0/en/partitioning-limitations-partitioning-keys-unique-keys.html)和 [InnoDB 分区限制](https://dev.mysql.com/doc/refman/8.0/en/partitioning-limitations-storage-engines.html)。我们的 orders 有外键，且主键和请求唯一键都没有 created_at，不能直接加时间分区。硬把时间塞进唯一键，会允许同一请求在不同日期再插一张单。

### 11.2 画出拆分前后的事务边界

垂直拆表把同一行的常用列和罕用列分开，如将发票抬头和长备注放进以订单号为主键的详情表。垂直分库把订单域与库存域放到不同数据库服务。水平拆分则让不同用户的订单放在不同位置，表结构相同。三者可以组合，但只有先画出边界才知道哪条旧承诺已经失效。

```mermaid
flowchart TD
    C[下单请求] --> R[用户路由]
    R --> A[订单分片甲]
    R --> B[订单分片乙]
    A --> E[预留事件]
    B --> E
    E --> S[库存库]
    S --> O[结果事件]
    O --> R2[按用户回写]
```

第 5 章同一个连接在同一个 InnoDB 事务里改 stock 和 orders，外键还能检查商品。图中两个实例各有一套日志，订单库回滚不能撤销库存库已经提交的扣减。跨实例也不能沿用原来的本地外键。迁移设计必须说明如何替代商品存在性检查、请求唯一性、原子扣减和对账。仅在 SQL 前拼一个表名后缀解决不了这些问题。

### 11.3 路由实验，什么查询被迫广播

假设只有两个物理分片，先用非负用户号取模。逻辑分片号为 0、1。用现成样本模拟，无需真建两个库。

```sql
SELECT id,user_id,request_id,sku,
       MOD(user_id,2) AS by_user,
       MOD(id,2) AS by_order,
       MOD(sku,2) AS by_sku
FROM orders ORDER BY id;
```

| 订单 | 按用户 | 按订单 | 按 SKU |
|---|---:|---:|---:|
| 101 | 1 | 1 | 0 |
| 102 | 1 | 0 | 0 |
| 103 | 0 | 1 | 0 |
| 104 | 1 | 0 | 0 |
| 105 | 1 | 1 | 0 |

按用户分，7 的订单都去 1，同一用户请求号一定落在同一棵唯一索引上。用户订单列表只查一处。客服只有订单号时，需要订单到用户或分片的映射，或从订单号解码稳定路由信息。按订单分，列表要查两个分片，若每次重试先生成新订单号，甚至会让同一请求分散到两张唯一索引。按 SKU 分，本例恰好全是偶数，一台机器闲着。换哈希可以减轻低位规律，但同一爆款反复出现仍会集中。

若入口经常只有订单号，映射表谁来写？可以在创建订单的本地事务里记录待发布的映射事件，异步更新查询目录。目录是可重建的派生数据，短时间可能缺失。刚下单时直接保留用户路由信息，目录查空时有回查策略。若业务要求目录与订单同时可见，就不能悄悄接受这个异步窗口。

Java 中哈希结果可能为负，路由要统一输入编码、哈希算法和非负取模规则。客户端、中间件和离线作业要共享测试向量。使用 ShardingSphere 等中间件时，还要在实际配置里观察逻辑 SQL 被改写成几条物理 SQL、执行在哪些节点、是否需要内存归并。代理或客户端路由改变接入方式，无法决定哪条业务约束可以放宽。

<!--lab:my-route-->

### 11.4 唯一、时间有序和能路由是三件事

| 方案 | 优势 | 问题与检查项 |
|---|---|---|
| 单库自增 | 简单、局部性好 | 多库独立计数会撞号，回滚有空洞 |
| 分配号段 | 一次取一批，本地发号 | 节点失效可能浪费余号，号段不能重复发 |
| 时间、节点、序列组合 | 节点内高效，大体有序 | 时钟回拨、节点号重复、序列耗尽 |
| 随机 UUID | 无中心协调 | 键宽、随机写、缺乏自然路由 |

试设计一个非负有符号 BIGINT，保留符号位，41 位毫秒差、10 位节点号、12 位毫秒内序号。合计 63 位，每个节点每毫秒有 4096 种序号，节点最多 1024 个，时间跨度约 `2^41/(1000×3600×24×365.25)≈69.7` 年。这是编码容量，不能当成实际数据库吞吐。

```sql
SET @delta_ms=12345, @worker=17, @seq=9;
SET @oid=(@delta_ms << 22) | (@worker << 12) | @seq;
SELECT @oid, @oid >> 22 AS elapsed_ms,
       (@oid >> 12) & 1023 AS worker_no,
       @oid & 4095 AS seq_no;
```

解码应得到 12345、17、9。达到序号上限时等待下一毫秒或拒绝，回拨时暂停、隔离或切到经过验证的逻辑时间，节点号需防两个进程同时持有。节点号表示谁发了号，用户数据迁移后不一定还在那里。不要把发号机器当成永久物理分片。也不要按 ID 推断两台机器的严格提交顺序。

<!--lab:my-id-->

### 11.5 跨库分页为什么越翻越贵

运营想看所有用户最近三张订单。按用户分片后，0 号返回 103，1 号局部前三是 105、104、102。比较两路队首，先拿 105，再拿 104，然后 103 胜过 102。结果为 105、104、103。不能把各分片的结果简单拼接，因为不同用户的时间交错。

为什么每片最多取三张就够？任何排在某片第四的订单，在同一全局排序规则下，前面至少已有该片三张，不可能进入全局前三。推广到 S 个分片，求前 K 条可先拉至多 `S×K` 条，用优先队列做多路归并。每取一条，只补它所在那一路的下一条。排序必须有全局唯一的决胜键。若编号只在分片内唯一，还需纳入稳定的分片标识。

若查偏移 100000 后的 20 条，朴素方案要向每片请求最多 100020 条，16 片最多 1600320 条候选。用上一页全局末条的时间和编号做边界，各片各取 20 条，合计最多 320 条，再归并。各库快照仍可能处于不同时点，运营实时浏览可说明这种语义，严格报表更适合在有统一截止位置的分析库里生成。

相同的合并陷阱也出现在平均数。0 号一张订单金额 37800 分，1 号若只看已支付单也恰好一张，直接平均碰巧正确。换成全体未取消单，1 号有 101、102、105 三张，合计 49600 分。全局应算 `(37800+49600)/4=21850` 分。直接平均两个分片的均值会让小分片权重过大。跨片去重计数还需证明集合互斥，否则局部 DISTINCT 的和也不对。

<!--lab:my-merge-->

#### 在一台机器上模拟两次跨片取数

把分片号算成一列，就能让窗口函数代替两个独立列表。每片先按统一规则编号，截下局部前三，最后才做全局前三。为了便于检查，先把最后一行的 LIMIT 3 去掉，打印四张候选。

```sql
WITH local_lists AS (
 SELECT MOD(user_id,2) AS shard_no,id,created_at,
        ROW_NUMBER() OVER (
          PARTITION BY MOD(user_id,2) ORDER BY created_at DESC,id DESC
        ) AS pos
 FROM orders
)
SELECT shard_no,id,created_at,pos FROM local_lists
WHERE pos<=3 ORDER BY created_at DESC,id DESC LIMIT 3;
```

结果依次是 (1,105,局部 1)、(1,104,局部 2)、(0,103,局部 1)，挤掉的是 (1,102,局部 3)。若客户端把片 1 的“已取到 102”错当成“已交付 102”，下页就会从 101 开始。两个位置有不同含义。要么保留每路未消费的缓冲，要么用这次最后实际交给用户的 103 作为所有片共同的排他边界，下一次允许重新取到 102。

```sql
WITH next_lists AS (
 SELECT MOD(user_id,2) AS shard_no,id,created_at,
        ROW_NUMBER() OVER (
          PARTITION BY MOD(user_id,2) ORDER BY created_at DESC,id DESC
        ) AS pos
 FROM orders
 WHERE created_at<'2026-05-02 11:00'
    OR (created_at='2026-05-02 11:00' AND id<103)
)
SELECT shard_no,id,pos FROM next_lists
WHERE pos<=3 ORDER BY created_at DESC,id DESC LIMIT 3;
```

预期 (1,102,1)、(1,101,2)。试把边界从内层移到外层，同时保留 pos<=3。片 1 原来的局部第 4 条 101 在重新比赛前就被淘汰，结果只剩 102。这个错误和单库“先排名后过滤”完全相同。在真实分片里把游标条件推到每条物理 SQL，再各取 K，是保证候选完整性的必要步骤。

再假设片 0 超时，只从片 1 凑够三张。返回 105、104、102 看似满页，下一页再用 102 做边界，恢复的片 0 上那张 103 已经落到边界上方，永远不会显示。严格列表必须让本页失败或重试缺失分片，不能发一个声称完整的游标。若允许部分结果，应显式返回缺失来源和重新拉取的方式。即使分片都成功，迁移期同一订单同时从两边返回也会占用名额。最好按本次路由版本只向有权提供该桶的片取数。

### 11.6 拆开订单和库存，重写状态机

此处是新架构设计，不能直接把新状态写进第 2 章的 CHECK。增加 PENDING、REJECTED 等状态和独立预留流水。客户提交后先得到“处理中”，真正占到库存才转 NEW。这是一次对接口契约的改变。

```mermaid
sequenceDiagram
    participant O as 订单片
    participant M as 消息通道
    participant S as 库存库
    O->>O: 订单与事件同交
    O->>M: 发布预留请求
    M->>S: 投递订单号与数量
    S->>S: 去重 扣减 写结果
    S->>M: 发布预留结果
    M->>O: 送回结果
    O->>O: 条件迁移状态
```

1. 订单分片本地事务写 PENDING 和一条待发送事件。请求唯一键仍为用户加请求号。提交前失败，两者都没有。提交后发布进程掉线，重启扫未发事件。
2. 库存库用全局订单号和操作类型建立唯一处理记录。在同一本地事务内做条件扣减，持久记录成功或不足，同时写结果事件。若库存不足也要记住这一裁决，否则同一条消息在补货后重放可能变成成功。
3. 发布成功而标记前崩溃会造成重复投递。消费端遇到已处理记录时核对参数，返回原裁决，不能再扣。订单侧也仅允许从预期前态转移，迟到的成功消息不能把取消单变回待支付。
4. 取消先到、预留后到时，库存库需要按订单维护可串行更新的预留状态。可先留下已取消的终态记录，拒绝后到的预留。已占用才释放，释放过的重复取消不增加库存。每次状态变化都记录对应事件以便追溯。

这套方案追求通过重试、去重、补偿最终收敛。在中间时刻订单视图可能滞后，库存侧的检查应先看“初始量 = 可售 + 有效预留与已售数量”，再按订单号核对两侧状态和超时年龄。若业务必须同步给出强原子结果，应先考虑保留同库事务，或评估有协调器的分布式事务及其等待、故障恢复成本。MySQL 内部协调 redo 与 binlog 并没有替应用完成这件事。

### 11.7 扩容时如何证明没有漏掉一笔写入

直接把 `user_id % 2` 换成 `user_id % 3`，用户 8 从 0 变成 2，旧订单还在原库。换一个例子，把 0 到 5 的用户逐个算一遍，只有 0、1 落点不变。更灵活的办法是先算固定逻辑桶，例如 1024 桶，再维护桶到物理库的版本化映射。迁移时只变一部分桶的归属。

| 阶段 | 谁可以写 | 必须留下的证据 |
|---|---|---|
| 记录快照边界 | 旧库 | 快照对应的增量起点与保留期限 |
| 分批回填 | 旧库 | 桶号、主键进度、失败批次 |
| 顺序追增量 | 旧库 | 已应用位置、删除事件、幂等状态 |
| 短暂停该桶写入 | 暂停新写，排空旧事务 | 最终截止点和目标追平记录 |
| 校验与切路由 | 只允许新版本写新库 | 数量、金额、逐键差异、路由版本 |
| 观察与回退准备 | 新库 | 新写增量、反向同步或修复方案 |

最容易漏的是在途旧请求。仅刷新配置中心，新版本应用可能写新库，旧进程仍在写旧库。让写入口在提交路径校验归属版本，或在可靠的写屏障下排空旧写者，切换后拒绝旧版本。回填旧快照也不能覆盖已同步的新状态，尤其不能把已经删除的行复活。先完成基线再按序重放是一种容易推理的方案。

**练习。** 切换后发现目标库丢了一张旧单，立即把路由改回原库是否最安全？

**解。** 先看切换后有没有成功的新写。若没有且确认旧库完整，可以在写屏障下退回。若已有新订单，直接退回会让另一批订单消失。先冻结受影响桶的新写，保留两边日志和最后位置，按请求键、订单号、金额、状态与库存预留逐条找差，补齐反向增量或向前修复，核对后再开放单一写入口。两边总行数相等只能排除一类错误，不能证明两边是同一批订单。

### 11.8 迁移彩排，四张订单怎样骗过三项总计

把用户 7 所在的逻辑桶迁移到新库。为了能在一条 SQL 中对照两边，本轮用同一连接的两张临时表模拟两个库，字段只保留本次要核验的事实。两边不设跨库外键。这里的事件号是练习用连续整数，不能用订单 id 或墙钟时间代替真实增量位置。

#### 第一步，做一份会过期的快照

```sql
CREATE TEMPORARY TABLE old_bucket (
  id BIGINT PRIMARY KEY, uid BIGINT NOT NULL,
  req VARCHAR(40) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  sku INT NOT NULL, qty INT NOT NULL, cents INT NOT NULL,
  st VARCHAR(12) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  paid DATETIME(6) NULL, rev INT NOT NULL,
  UNIQUE KEY request_key(uid,req)
) ENGINE=InnoDB;
CREATE TEMPORARY TABLE new_bucket LIKE old_bucket;
INSERT INTO old_bucket
SELECT id,user_id,request_id,sku,qty,qty*price_cent,status,paid_at,1
FROM orders WHERE user_id=7;
INSERT INTO new_bucket SELECT * FROM old_bucket WHERE id<=102;
SELECT id,req,st,rev FROM new_bucket ORDER BY id;
```

旧侧初始四张为 101、102、104、105。先搬走 101 和 102，目标看到 101 PAID 和 102 NEW。真实回填需要在捕获增量的同时固定读取截面。这里为了让实验顺序可控，后半批 104、105 从未改动，仍能代表原快照。若有改动就必须另外保存原版，不能把不同时间的两次 SELECT 自动算成一个快照。

现在让旧侧发生三笔变化。第一笔给 102 付款，第二笔移除一条已取消的演练记录，第三笔加入等额的另一条历史取消记录。删除只发生在迁移副本，用来考核目标能否传播删除。真实请求键若需永久防重，归档后还得保留去重依据。

```sql
-- 位置 41，付款
UPDATE old_bucket SET st='PAID',paid='2026-05-04 09:30',rev=2
WHERE id=102 AND rev=1;
-- 后半批基线先搬到目标
INSERT INTO new_bucket SELECT * FROM old_bucket WHERE id>102;
-- 位置 42，移除旧取消单
DELETE FROM old_bucket WHERE id=104;
-- 位置 43，导入另一张历史取消单
INSERT INTO old_bucket VALUES (304,7,'archive-304',10,1,19900,'CANCELLED',NULL,1);
SELECT COUNT(*),SUM(qty),SUM(cents),
       SUM(CASE WHEN st='PAID' THEN cents ELSE 0 END) AS settled
FROM old_bucket;
SELECT COUNT(*),SUM(qty),SUM(cents),
       SUM(CASE WHEN st='PAID' THEN cents ELSE 0 END) AS settled
FROM new_bucket;
```

| 截面 | 行数 | 件数（含取消） | 下单金额（含取消） | 已支付 |
|---|---:|---:|---:|---:|
| 旧侧到 43 | 4 | 5 | 69500 | 29700 |
| 目标仅基线 | 4 | 5 | 69500 | 19900 |

金额是每单总分数，别再乘一次 qty。即使现在只补付款，所有四个指标也会完全相同，104 与 304 仍然没有对上。订单 104 的原请求号 c 在错误目标上还占着，304 对应的原请求却可能在新库被再次接受。面向用户的差异往往先从这些点暴露。

#### 第二步，把差额变成可修复的键

先从旧到新找缺行与同键差异，再反过来找多行。分两句也避开 MySQL 同一临时表在一个查询中被多次打开的限制。普通等号比较两个 NULL 会得到未知，所以把允许为空的支付时间用 NULL 安全等号比较。请求号按十六进制核对存储字节，避免比较规则隐藏尾部差异。

```sql
SELECT a.id,IF(b.id IS NULL,'missing','different') AS reason,
       a.st AS expected_st,b.st AS found_st,a.rev,b.rev
FROM old_bucket a LEFT JOIN new_bucket b ON b.id=a.id
WHERE b.id IS NULL OR NOT (
     a.uid=b.uid AND HEX(a.req)=HEX(b.req) AND a.sku=b.sku
 AND a.qty=b.qty AND a.cents=b.cents AND a.st=b.st
 AND (a.paid <=> b.paid) AND a.rev=b.rev)
ORDER BY a.id;

SELECT b.id,b.req FROM new_bucket b LEFT JOIN old_bucket a ON a.id=b.id
WHERE a.id IS NULL ORDER BY b.id;
```

应列出 102 different、304 missing，反查得到 104 c。105 两边的 paid 都是 NULL，应该判相同。把 <=> 换成 = 再考虑 102，如果它的状态和版本已追平，唯独一侧漏了 paid，其他各项相等，括号内变成未知，NOT 未知仍为未知，这一差异就被 WHERE 丢了。可以在后面追平后特意用一个回滚事务把目标 102 的 paid 改成 NULL，分别跑两种比较验证。[比较运算符](https://dev.mysql.com/doc/refman/8.0/en/comparison-operators.html)与[临时表限制](https://dev.mysql.com/doc/refman/8.0/en/temporary-table-problems.html)

在两台真实库之间无法直接运行本例的本地 JOIN。可以让源和目标按同一桶、同一已冻结位置，分别按主键升序流式输出。记左游标为 a、右游标为 b。如果 a.id 小，右边已经越过这个编号，报缺并只推进 a；反之报多并只推进 b。相等时逐列比对后同时推进，最后把没有耗尽的那边逐条报出。每一步至少消费一行，故总比较次数至多与两边行数之和同阶。

```text
旧侧    101  102       105  304
目标    101  102  104  105
操作    同   异   多   同   缺
推进    双   双   右   双   左
```

分批时两边要用相同的主键上下界。若各自随便取第一千行组成一批，一边在开头少一条，后面每批都会错位。单独再按 (uid,req) 导出一遍，可识别同一个逻辑请求落到不同主键的情形。实际订单还要带 created_at、原成交单价等未在练习表保存的字段，统一时区、小数秒、字符编码与 NULL 表示。

#### 第三步，模拟写完数据却没来得及记进度

增量读取器报自己已经读到 43。此刻目标仍然是基线。能作为重启依据的是**已经在目标提交的连续前缀**。先为本桶写一行进度，40 代表基线对应的增量起点之前。

```sql
CREATE TEMPORARY TABLE replay_cursor (
  bucket_id INT PRIMARY KEY, applied INT NOT NULL
) ENGINE=InnoDB;
INSERT INTO replay_cursor VALUES (7,40);
START TRANSACTION;
SELECT applied FROM replay_cursor WHERE bucket_id=7 FOR UPDATE;
UPDATE new_bucket SET st='PAID',paid='2026-05-04 09:30',rev=2
WHERE id=102 AND rev=1;
SELECT ROW_COUNT();
ROLLBACK;
SELECT st,rev FROM new_bucket WHERE id=102;
SELECT applied FROM replay_cursor WHERE bucket_id=7;
```

预期写中 1 行，回滚后 (NEW,1) 和 40。这里用回滚模拟提交前失败，不需要真的让机器断电。下面把 41 至 43 放进同一笔目标事务演示批量提交。逐句核查每个受影响行数，任意一项不符合或出现重复键立即整笔回滚，不能继续执行最后的提交。

```sql
START TRANSACTION;
SELECT applied FROM replay_cursor WHERE bucket_id=7 FOR UPDATE;
-- 仅当返回 40 才执行以下批次
UPDATE new_bucket SET st='PAID',paid='2026-05-04 09:30',rev=2
WHERE id=102 AND rev=1;
SELECT ROW_COUNT();
DELETE FROM new_bucket WHERE id=104 AND rev=1;
SELECT ROW_COUNT();
INSERT INTO new_bucket VALUES (304,7,'archive-304',10,1,19900,'CANCELLED',NULL,1);
SELECT ROW_COUNT();
UPDATE replay_cursor SET applied=43 WHERE bucket_id=7 AND applied=40;
SELECT ROW_COUNT();
COMMIT;
```

四次都应为 1，进度 43，再跑双向检查均为空。设提交后还来不及向读取器确认就退出，重启者先锁定进度读到 43，跳过整个已提交批次。若先把进度存在另一台机器，再提交数据，宕机后可能看到 43 与旧数据并存，读取器将永久跳过缺口。如果 42 失败而 43 已有成功记录，只能确认连续位置到 41。真实日志位置可以是文件与偏移或 GTID 集合，不能照抄本例用数字加一判断事务是否连续。源端一笔事务跨多行时，目标端不能在事务中间发布已完成的位置。

演练表是临时表，断开连接连数据也会丢。工程实现的进度与目标记录必须使用同一可持久事务资源。若实际消费者按多个桶并行应用，需另行处理跨桶源事务的原子可见性，不能把每个桶的最大序号拼成全局快照。

#### 第四步，故意让迟到的回填污染一次结果

```sql
START TRANSACTION;
UPDATE new_bucket SET st='NEW',paid=NULL,rev=1 WHERE id=102;
INSERT INTO new_bucket VALUES (104,7,'c',10,1,19900,'CANCELLED',NULL,1);
SELECT applied FROM replay_cursor WHERE bucket_id=7;
SELECT id,st,rev FROM new_bucket ORDER BY id;
ROLLBACK;
```

进度仍为 43，却多出 104，102 退回旧版。对 102 增加“传入版本必须更大”的条件能拦住覆盖。对 104 做同样判断却找不到可比较的行。物理删除带走了版本，所以不能假定只靠行内版本就能对付迟到插入。最简单的做法是等所有基线写者真正停止且不再重试后才追增量。若一定要交错处理，需要按主键保留删除位置及版本，拒绝不晚于它的历史事件，直到确定所有可能早于该位置的来源都不再发送。

```sql
DROP TEMPORARY TABLE replay_cursor,new_bucket,old_bucket;
```

### 11.9 旧进程醒来之后还能写吗

路由缓存里的桶 7 仍指着旧库，版本 12。控制面打算发布版本 13。假设旧进程在网络暂停之前已经检查过版本，恢复之后才提交。单独读一次配置中心无法排除这笔写入。下面把写入许可放到与业务写同一数据库的持久表里，实验只验证旧侧的栅栏。A 与 B 要分别连接。

```sql
-- A
CREATE TABLE owner_lab (
  bucket_id INT PRIMARY KEY, epoch INT NOT NULL, writable TINYINT NOT NULL
) ENGINE=InnoDB;
CREATE TABLE accepted_lab (
  seq INT PRIMARY KEY, bucket_id INT NOT NULL, epoch INT NOT NULL
) ENGINE=InnoDB;
INSERT INTO owner_lab VALUES (7,12,1);
START TRANSACTION;
SELECT epoch,writable FROM owner_lab WHERE bucket_id=7 FOR SHARE;
-- 看见 12 和 1，保留共享锁
-- B
START TRANSACTION;
UPDATE owner_lab SET writable=0,epoch=13 WHERE bucket_id=7 AND epoch=12;
```

B 需要排他锁，等 A。A 此时有权完成已经获准的旧写。所有写者必须在同一事务里持有共享锁直到结束。正常写者彼此可以共享这把锁，切换操作需要等待它们全部离开。

```sql
-- A
INSERT INTO accepted_lab VALUES (1,7,12);
COMMIT;
-- B 返回后
SELECT ROW_COUNT();
COMMIT;
SELECT * FROM accepted_lab;
```

B 应命中 1 行并能查到 (1,7,12)。旧库的最终截止点必须覆盖这一行。现在让仍拿着版本 12 的 A 重试，使用锁定读得到许可，条件不满足时 SQL 本身不产生候选行。

```sql
-- A
START TRANSACTION;
SET @current_epoch=NULL,@can_write=0;
SELECT epoch,writable INTO @current_epoch,@can_write
FROM owner_lab WHERE bucket_id=7 FOR SHARE;
INSERT INTO accepted_lab(seq,bucket_id,epoch)
SELECT 2,7,12 WHERE @current_epoch=12 AND @can_write=1;
SELECT ROW_COUNT();
ROLLBACK;
SELECT * FROM accepted_lab;
DROP TABLE accepted_lab,owner_lab;
```

应为 0，表中只有序号 1。工程实现需要对缺失守卫行、读失败、超时都拒绝写入，并验证受保护的桶与业务记录一致。不要沿用上一轮的会话变量。此方案只在每条写路径都服从协议时成立。拥有直写权限且绕过检查的旧脚本仍然危险。若一个事务涉及多个桶，先按统一顺序取得全部许可，避免迁移与业务各持一半。

```mermaid
flowchart TD
    A[旧侧允许版本12] --> B[等待已入场事务结束]
    B --> C[旧侧拒写并固定最终位置]
    C --> D[目标追平并逐键比对]
    D -->|有差异| E[两边继续拒写并修复]
    E --> D
    D -->|通过| F[新侧允许版本13]
    F --> G[发布新路由并验证旧请求被拒]
```

最后估一次冻结时间。假定还差 12 万条事件，目标每秒稳定应用 3000 条，旧侧每秒仍产生 2400 条。净追赶速度只有 600 条每秒，自然追平约需 200 秒。立即停写也要回放 40 秒。若停写只给 10 秒，且排空、验证、发布合计要 6 秒，能留给回放的只有 4 秒，冻结时积压上限约为 12000 条。维持当前速度，至少还要先在线追 `(120000−12000)/600=180` 秒。这个预算假定事件成本近似、没有超大事务并且验证已分批预做。若产生速度升到每秒 3200 条，积压反而每秒增 200 条，单纯再等十分钟只会多出 12 万条。此时先限速或提高应用能力，再重新评估切换窗口。

## 12. 高频自测题与参考资料

### 12.1 闭卷复盘，第一张发货单从哪里来

把开头的事故补全。用户 7 购买两把键盘，请求号 e，订单号 106。请求先超时，列表又显示为空。客服拿到了下列事实，时间顺序已经排好：

```text
A  主库条件扣减影响 1 行，订单插入成功
B  引擎准备完成，binlog 中该事务完整且已持久
C  主库进程退出，客户端没有收到提交回应
D  副本已接收这笔事务，应用线程还在处理前一笔
E  客户端用原请求号重试
```

先在纸上回答。主库恢复后应有几张订单、多少库存？D 时刻能否给用户答复“下单失败”？E 再执行条件扣减返回零行，该走哪条分支？若仓库收到同一条事件两遍，数据库唯一键能单独防止两次发货吗？

**解题过程。** B 提供了准备状态对应的完整持久提交依据，恢复会完成这笔普通事务。原五张加 106 是六张，键盘占用从四件升到六件，可售 0。D 的接收位置只说明日志到达，列表查不到不能裁决失败。E 扣减为零时先回滚，用主库新视图按 (7,e) 查到 106 并核对商品数量，返回已有订单。仓库要根据发货业务键去重，不能认为订单表唯一就保证外部操作只发生一次。若调用外部物流后回执丢失，也要使用对方支持的幂等键或查询运单结果。

把 B 改成“仅有部分行事件，缺少完整事务结束，且重启未找到有效提交依据”。这时准备事务应回滚，回到五张订单、两件库存。先前若已在提交前通知仓库，就产生幽灵发货。这是待发送事件要和订单一起提交的理由。

### 12.2 口试一，给定 SQL 先画候选集合

```sql
SELECT id,created_at FROM orders
WHERE user_id=7 AND status='NEW'
ORDER BY created_at DESC,id DESC LIMIT 2;
```

**问题一。** 在原始五行上，沿 ix_feed 逆序走，先后检查哪些编号？若补取 price_cent 又如何？

**解。** 定位用户段尾，先看到 105，命中。104 已取消，跳过。102 命中，够两条就停。101 不必读到。原查询所需列都在索引里，计划可覆盖。补单价要取聚簇记录，下推若生效可以避免为 104 取单价。若优化器选择全表扫描，则以上只是候选路径推演，应和真实计划分开回答。

**问题二。** 加了 `(user_id,status,created_at,id)`，可以删除 ix_feed 吗？若订单一共只有五张呢？

**解。** 新树适合固定状态的列表。全部状态按时间混排时它先分 status，可能需要额外排序。查清两个接口各自的流量、状态比例、排序开销和索引维护代价。五行时全扫也可能最便宜，不能用它证明线上哪棵树值得保留。

**问题三。** `WHERE request_id=123` 为什么可能查错，还可能变慢？如果改成字符串参数，一定能命中原唯一索引吗？

**解。** 数字比较可能把文本前导零等区别抹掉，文本有序性不能直接支持同样的数字等值查找。换成字符串可以恢复预期比较语义，但 `uq_request` 首列是 user_id，缺少用户仍不能直接做完整唯一点查。更重要的是，同一请求号在不同用户间本就可以重复。

### 12.3 口试二，改一个时点再问一遍

设 A 处于 RR。A 开事务，B 插入并提交 106，A 普通查到 106。C 删除 106 并提交，A 又读一次，接着 `FOR UPDATE` 读一次。这里只讨论行可见性，忽略删除对库存的影响。

**预测。** 后两次分别读到什么？若 A 开头用了 WITH CONSISTENT SNAPSHOT 呢？

**解。** 默认情形第一张视图在 B 提交后建立。C 的删除对旧快照不可见，第二次普通读仍能重建 106。锁定读面向当前记录，找不到活行，在 RR 下还可能保护缺失键所在间隙。若显式在 B 前创建快照，前两次普通读就都没有 106，最后锁定读仍为空。若 A 改为 RC，第一次有、第二次无。

**追加。** 视图记录 active={21,25}，L=21，H=30，创建者已经另列且没有改目标行。目标版本号从新到旧为 31、25、28、19。25 刚提交，应该返回哪个版本？

**解。** 31 达到未来区，25 在创建时活跃，之后提交不会改写集合。28 位于中间且不在集合，返回 28。要使时间线成立，25 必须在写该行之前已经获得编号，等 28 提交才写入，31 又要等 25 释放锁后才能写出最新版本。若说 25 仍持有该行排他锁时 31 已经写完，就应先指出题设矛盾。

### 12.4 口试三，遇到阻塞先画边

**场景。** A 锁键盘，再等鼠标。B 锁鼠标，正在调用一个迟迟没返回的外部接口。监控只看到 A 等 B。这是死锁吗？

**解。** 只有 A 指向 B 一条数据库等待边，尚无数据库锁等待环。优先查 B 的事务开始时间和外部调用。若外部接口又要等 A 返回，可能形成跨系统循环，InnoDB 未必能看到完整依赖。把外部交互移出持锁区间，设置超时和补偿。若 B 接着也申请键盘，才在库内形成可检测的环。

**变式。** A 执行 `WHERE sku=15 FOR UPDATE` 返回空，B 插 16 却等。改成 RC 会牺牲什么？

**解。** 先确认 stock 的相邻主键是 10、20，RR 缺失点查可能锁住整个间隙。RC 一般释放这类搜索间隙限制，并发插入更容易成功，但两次普通读可看到不同集合。若原业务依赖范围内不得出现新行，需重新设计约束或共同锁定点。重复键检查和外键检查仍可阻塞。

### 12.5 口试四，读计划和预算

**题。** 某连接计划外层估计读 5000 行，filtered 为 2%，内层估计每轮读 3 行。实跑外层实际输出 1500 行，内层每轮平均输出 2 行，loops 为 1500。可以直接说“内层扫描 3000 行，估计和真实只差十倍”吗？

**解。** 估计外层只输出 `5000×0.02=100` 行，因此预计内层检查约 300 行。实跑内层输出约 3000 行，但检查量可能更多。比较时一个是检查量，一个是输出量，不能直接报十倍。可以确定的是外层输出偏差约 15 倍，先查用户与状态的相关性、统计和实际参数。若父节点有 LIMIT，还要看它是否提前结束子节点。

**题。** 同一报表要显示“每个 SKU 已支付件数”，没成交的 SKU 也要列出。写 SQL 并列出结果。

```sql
SELECT s.sku, COALESCE(SUM(o.qty),0) AS sold
FROM stock s
LEFT JOIN orders o ON o.sku=s.sku AND o.status='PAID'
GROUP BY s.sku ORDER BY s.sku;
```

**解。** 10 为 3，20 与 30 均为 0。20 有单但尚未支付，30 完全无单，两个零来源不同。换成 COUNT(o.id) 得到的是已支付订单数，10 会变成 2。把状态放到 WHERE 则连两个零所在的商品行都会失去。

### 12.6 上机结课，一份可以交给同事复核的记录

恢复基线，分别完成以下三项，每项要交原始 SQL、执行次序、预期、实际观察和一条可能推翻解释的反例。

1. **两人各买最后两件。** A、B 使用不同订单号和请求号。A 条件扣减并暂不提交，B 执行同样扣减。先试 A 回滚，再试 A 连同订单提交。两轮分别记录 B 的影响行数。
2. **同一请求重放。** 让成功订单的用户和请求号保持不变，更换候选订单号，先重放相同参数，再换数量。记录返回已有单和参数冲突的分界。
3. **副本落后时的读路径。** 只用纸面时间线也能做。标出源端提交、接收完成、应用完成、读取快照建立四个点。设计一个等待成功却仍读空的次序并修复。

**验收答案。** 第一轮 A 回滚后 B 应能扣 2，B 回滚恢复基线。第二轮 A 成功提交 106 后 B 命中零行，B 不插订单并回滚。两次都执行第 2 章对账，所有差额应为 0。重放 (7,e) 即使库存为零也要查原结果，同参数返回 106，换成数量 1 则拒绝键复用。副本先建 RR 视图，再追完提交并等到目标 GTID，旧视图仍看不见。先完成等待，再开启新读取事务。最后一轮实验若仅新增 106 且独占基线，按第 6 章清理脚本恢复，确认库存为 2、3、4，订单五行。

如果只能带一张纸去面试，在正面画两棵树、版本链和等待环，背面画提交与复制时间线。给每张图填入同一张订单的具体数字，说明它在哪个时点对谁可见，哪一步失败会撤销，哪一步需要查证，哪一步可以安全重试。

### 工单 417 · 没有收到提交回执，如何找回那笔订单 {#case-417}

工单 417 里，用户 417 买一把键盘，请求号是 `R417`。网关 100 ms 超时，工作线程在第 104 ms 才发出更新。客服查询订单列表时没有找到这一单。仓库也还没收到通知。现在再提交一次，会不会扣掉两把键盘？

要使答案可以检验，我们在本书的 `forge_shop` 实验库重放。要求 MySQL 8.0、InnoDB，两个独立连接都指向同一个可写主库。沿用 `orders` 表上的 `UNIQUE(user_id, request_id)`。使用刚初始化的样本，先确认 `sku=10` 可售数为 2、下列订单号未被占用、用户 417 从未使用过这个请求号。若已做过实验，换一份干净的样本。不要通过删除业务记录重置环境。

```sql
USE forge_shop;
SELECT @@server_uuid, CONNECTION_ID(), @@session.transaction_isolation;
SELECT available FROM stock WHERE sku=10;
SELECT id, user_id, request_id, status FROM orders
WHERE id IN (941701, 941702) OR (user_id=417 AND request_id='R417');
```

#### 第一幕，两个说法都可能为真

连接 B 扮演客服的长事务。先执行下面的只读操作，保留事务。

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
SELECT id FROM orders WHERE user_id=417 AND request_id='R417';
```

连接 A 模拟已经超过网关截止时间的工作线程。该轮报价固定为 12900 分。逐句执行，每一步都要检查结果。若库存更新影响行数不是 1，或插入报错，立即 `ROLLBACK` 并停止这一轮。

```sql
START TRANSACTION;
UPDATE stock SET available=available-1, ver=ver+1
WHERE sku=10 AND available>=1;
SELECT ROW_COUNT() AS changed;
INSERT INTO orders
  (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES
  (941701,417,'R417',10,1,12900,'NEW',UTC_TIMESTAMP(6));
COMMIT;
```

假装最后一行的返回包没到客户端。这里有意保留人能看到的提交回执作为答案，避免为了演示而真的断开网络。回到 B，连续执行两次查询。

```sql
SELECT id, status FROM orders WHERE user_id=417 AND request_id='R417';
SELECT id, status FROM orders WHERE user_id=417 AND request_id='R417'
FOR SHARE;
ROLLBACK;
```

普通查询还是空集，随后加锁的查询读到 `941701, NEW`。第一条沿用 B 在 A 提交之前建立的快照。第二条要对实际索引记录加共享锁，在没有其他写者阻塞的前提下读取已提交的新行。服务器没换，查询条件也没换，差异来自读取方式。这里把两种方式混在一个事务中是为了观察，业务确认流程可以直接结束旧只读事务，在主库开启新的短查询。对照 [InnoDB 一致性读](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html) 与 [加锁读](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html) 阅读。

#### 第二幕，唯一键拦住了第二张订单，能拦住第二次扣减吗

连接 B 不再查询旧快照。它扮演错误实现的重试线程，先对库存动手，再尝试插入另一张订单。在交互客户端逐句执行，遇到预期的重复键错误后仍要手动执行检查和回滚。

```sql
START TRANSACTION;
UPDATE stock SET available=available-1, ver=ver+1
WHERE sku=10 AND available>=1;
SELECT ROW_COUNT() AS changed;
INSERT INTO orders
  (id,user_id,request_id,sku,qty,price_cent,status,created_at)
VALUES
  (941702,417,'R417',10,1,12900,'NEW',UTC_TIMESTAMP(6));
```

预期 `changed=1`，插入因 `uq_request` 冲突而失败。不要在应用里捕获这个异常后直接正常返回，让外层事务误以为该提交。B 此刻执行：

```sql
SELECT available AS own_uncommitted FROM stock WHERE sku=10;
ROLLBACK;
SELECT available AS confirmed FROM stock WHERE sku=10;
SELECT id,sku,qty,price_cent,status FROM orders
WHERE user_id=417 AND request_id='R417';
```

回滚前读到 0，回滚后读到 1，最后只有最初的 941701。重复键错误通常只回滚出错的那条语句，前一条成功更新仍在本事务里。错误分支如果走到 `COMMIT`，唯一约束完好无损，库存却丢了一件。这个故障有一个非常容易遗漏的特征，查重复订单永远返回零行。要核验的是总量守恒。不同错误的回滚范围见 [InnoDB 错误处理](https://dev.mysql.com/doc/refman/8.0/en/innodb-error-handling.html)。

```sql
SELECT s.sku, s.initial_qty, s.available,
       COALESCE(SUM(CASE WHEN o.status IN ('NEW','PAID')
                         THEN o.qty ELSE 0 END), 0) AS reserved,
       s.initial_qty - s.available -
       COALESCE(SUM(CASE WHEN o.status IN ('NEW','PAID')
                         THEN o.qty ELSE 0 END), 0) AS gap
FROM stock AS s LEFT JOIN orders AS o ON o.sku=s.sku
WHERE s.sku=10
GROUP BY s.sku,s.initial_qty,s.available;
```

初始 6 把，原有 4 把被占用。新增订单再占用 1，把可售数降到 1，缺口 `6−1−5=0`。假如错误地保留第二次扣减，缺口会变成 1。这个公式依赖实验表的业务规则。现实中如果存在仓库调拨、预留过期或部分退款，必须把这些事实也纳入对账，先统一取数时点。

<!--lab:my-case-->

#### 第三幕，新事务查不到，也还不能断言失败

把顺序再挪一格，设 A 的事务仍未决定提交或回滚时，B 已经在主库开启全新的一致性读。B 当然可能看到空集。即使再查三次，也只是三个时刻都没有可见的已提交版本。A 完全可能在第四次之前成功。要重试，必须沿用同一请求号，并让两个尝试在数据库中争用同一个唯一约束。任何失败的尝试都要先完整结束自己的事务，再读取赢家的结果。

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

图中回到查询的一条边需要次数和总时间限制。还要分清主键冲突与 `uq_request` 冲突。若撞的是订单号而用户和请求号并不存在，不能把别人的订单返给当前顾客。若同一请求重放时发现订单已经取消，也不能把同一号当成允许重新购买的许可。

**把答案写给客服。** 此例可答复“原请求已生成订单 941701，当前状态 NEW，库存剩余一件”。不能答复“已经付款”或“仓库已发货”。前者还需支付记录，后者要看出库事实。若重试带来了新的报价，就要进一步决定哪几个字段构成这次购买的身份。

> **跨书实训 4 / 8**　[上一篇 · 一张延迟曲线能给垃圾回收定责吗](03-JVM.md#case-417)　·　[下一篇 · 重试遇到新价格，还算同一个请求吗](12-分布式基础.md#case-417)

### 12.7 按问题回到原始资料

先把实验里的一个现象写成问题，再带着问题读手册。官方资料按本课的 MySQL 8.0 版本选取，源码页用于理解字段名，中文文章适合回顾概念。

| 想核对的现象 | 建议阅读与复验 |
|---|---|
| 一条二级索引为什么能给出主键 | [聚簇索引与二级索引](https://dev.mysql.com/doc/refman/8.0/en/innodb-index-types.html)，重做第 4 章只取 id 与多取单价的对照 |
| 索引里有状态，为什么还要经过取消单 | [范围访问](https://dev.mysql.com/doc/refman/8.0/en/range-optimization.html)和[索引条件下推](https://dev.mysql.com/doc/refman/8.0/en/index-condition-pushdown-optimization.html)，分开标出扫描与过滤 |
| 为什么旧视图会漏掉已提交的新行 | [一致性读](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html)和[版本存储](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)，重排第 7 章的事务顺序 |
| 空查询为什么能挡住插入 | [InnoDB 锁](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking.html)和[锁等待关系](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-data-lock-waits-table.html)，对照 15 和 16 的实验 |
| 超时后能否只重试最后一句 | [事务错误处理](https://dev.mysql.com/doc/refman/8.0/en/innodb-error-handling.html)，分别检查 1062、1205、1213 |
| 崩溃后究竟哪笔下单有效 | [二进制日志](https://dev.mysql.com/doc/refman/8.0/en/binary-log.html)和[引擎恢复](https://dev.mysql.com/doc/refman/8.0/en/innodb-recovery.html)，画出事务完整边界 |
| 如何证明优化有效 | [EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.0/en/explain.html)与[计划字段](https://dev.mysql.com/doc/refman/8.0/en/explain-output.html)，核对估算、循环和输出单位 |

中文复习可对照 JavaGuide 的[索引详解](https://javaguide.cn/database/mysql/mysql-index.html)、[事务隔离与 MVCC](https://javaguide.cn/database/mysql/transaction-isolation-level.html)、[三类日志](https://javaguide.cn/database/mysql/mysql-logs.html)。遇到“总是”“一定”“只需要”这类结论，尝试改一个前提，例如把普通读换为锁定读、已存在的键换成缺失键、进程退出换成整机掉电，再回到本书对应实验验证。
