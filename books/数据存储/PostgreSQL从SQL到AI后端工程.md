# PostgreSQL：从 SQL 到 AI 后端工程

## 怎么用这份笔记

- 先按 0 学习地图建立主线，再逐阶段阅读；每章开头配结构图，正文保留完整原理、代码与示例。
- 面试前重点看每章的「高频面试题」与最后的查漏补缺章节。
- 例程与命令建议在本地跑一遍，结合 AgentHub / Interview-Forge 项目理解。

## 目录

- [0. 学习地图：PostgreSQL 面试考什么](#0-学习地图postgresql-面试考什么)
- [1. 基础与 SQL](#1-基础与-sql)
- [2. 表设计与数据建模](#2-表设计与数据建模)
- [3. 索引与查询优化](#3-索引与查询优化)
- [4. 事务、锁与 MVCC](#4-事务锁与-mvcc)
- [5. 存储、日志与高可用](#5-存储日志与高可用)
- [6. Python、SQLAlchemy 与 FastAPI](#6-pythonsqlalchemy-与-fastapi)
- [7. AI Agent 项目实战与综合面试](#7-ai-agent-项目实战与综合面试)
- [8. 高频面试题与查漏补缺](#8-高频面试题与查漏补缺)

## 0. 学习地图：PostgreSQL 面试考什么

### 本章结构图

```mermaid
mindmap
  root((PostgreSQL 从 SQL 到 AI 后端))
    基础与建模
      0 学习地图
      1 基础与 SQL
      2 表设计与建模
    查询与索引
      3 索引原理
        B+ 树 / 联合索引 / 覆盖索引
      4 查询优化与执行计划
    事务与并发
      5 事务与 ACID
      6 隔离级别与 MVCC
        xmin / xmax / 快照 / ReadView
      7 锁与并发控制
        行锁 / 间隙锁 / SKIP LOCKED
    存储与工程
      8 存储 / WAL / 高可用
      9 Python / SQLAlchemy / FastAPI
      10 AI Agent 实战
        评测 / 幂等 / Outbox / RLS / pgvector
```

考虑到你的 AgentHub、Interview-Forge 项目采用 PostgreSQL，以及你的求职方向主要是 **AI Agent 开发、AI 应用开发、Python 后端和相关算法岗位**，我建议以 PostgreSQL 为主线，以 MySQL 作为面试知识补充。

两者在 SQL、索引、事务、锁、MVCC、查询优化等方面存在大量共通知识，没有必要分别完整学习两套数据库课程。

我们的学习目标是：

- **项目开发：** 能够设计数据库表、编写 SQL、使用 ORM、管理事务及进行性能优化。
- **原理理解：** 理解索引、MVCC、锁、事务隔离和数据持久化。
- **面试需求：** 掌握关系型数据库高频八股，同时能够回答 PostgreSQL 与 MySQL 的区别。
- **系统设计：** 将数据库与已经学习的 Redis、FastAPI、消息队列、Agent 执行系统串联起来。

建议划分为 **七个阶段**。

### 第一阶段：关系型数据库基础与 SQL

**重要程度：★★★★★｜项目开发基础**

首先掌握数据库的基本概念和常用 SQL，建立对关系型数据库的整体认识。

| 章节 | 学习内容 |
|--------|--------|
| 1.1 数据库基础 | Database、Schema、Table、Row、Column |
| 1.2 数据类型 | INTEGER、BIGINT、VARCHAR、TEXT、BOOLEAN、TIMESTAMPTZ、UUID |
| 1.3 基本 SQL | SELECT、INSERT、UPDATE、DELETE |
| 1.4 查询条件 | WHERE、ORDER BY、LIMIT、DISTINCT |
| 1.5 聚合查询 | COUNT、SUM、AVG、GROUP BY、HAVING |
| 1.6 多表查询 | INNER JOIN、LEFT JOIN、RIGHT JOIN |
| 1.7 进阶查询 | 子查询、CTE、窗口函数 |
| 1.8 特殊值处理 | NULL、COALESCE、CASE WHEN |
| 1.9 SQL 执行顺序 | 理解 SQL 的逻辑执行过程 |
| 1.10 PostgreSQL 特色语法 | RETURNING、ON CONFLICT、UPSERT |

这一阶段结合 AgentHub 的用户表、Agent 表、评测任务表、执行记录表进行学习。

例如：

```sql
SELECT
    agent_id,
    COUNT(*) AS total_runs,
    AVG(score) AS avg_score
FROM evaluation_results
GROUP BY agent_id
ORDER BY avg_score DESC;
```

重点掌握如何使用 SQL 完成数据查询、关联、统计和分析。

**MySQL 穿插内容：** 基本 SQL 语法差异、自增主键、UPSERT、数据类型差异。

### 第二阶段：数据库表设计与数据建模

**重要程度：★★★★★｜实际项目开发重点**

这一阶段解决如何设计一个结构合理、便于维护和扩展的数据库。

| 章节 | 学习内容 |
|--------|--------|
| 2.1 数据库约束 | PRIMARY KEY、FOREIGN KEY、UNIQUE、NOT NULL、CHECK |
| 2.2 主键设计 | 自增 ID、UUID、业务主键 |
| 2.3 表之间的关系 | 一对一、一对多、多对多 |
| 2.4 数据库范式 | 第一、第二、第三范式 |
| 2.5 反范式设计 | 冗余字段、读写性能权衡 |
| 2.6 JSON 与 JSONB | PostgreSQL 半结构化数据存储 |
| 2.7 数据生命周期 | 创建时间、更新时间、软删除 |
| 2.8 多租户设计 | tenant_id、数据隔离 |
| 2.9 状态机建模 | 任务状态、合法状态转换 |
| 2.10 数据库设计规范 | 命名、约束、字段类型、审计字段 |

结合你的 AgentHub，可以使用以下业务模型进行学习：

```mermaid
flowchart TD
    n1["User 用户"]
    n2["Agent 智能体"]
    n1 --> n2
    n3["AgentRun 运行记录"]
    n2 --> n3
    n4["ToolCall 工具调用"]
    n3 --> n4
    n5["Evidence 执行证据"]
    n3 --> n5
    n6["Approval 审批记录"]
    n3 --> n6
    n7["KnowledgeBase 知识库"]
    n1 --> n7
    n8["Document 文档"]
    n7 --> n8
    n9["EvaluationRun 评测任务"]
    n1 --> n9
    n10["EvaluationResult 评测结果"]
    n9 --> n10
```

尤其需要掌握 PostgreSQL 的 **JSONB**。

Agent 工具调用参数、模型配置、执行轨迹和评测指标通常具有动态结构，JSONB 能够很好地支持这类数据。

但关系型字段与 JSONB 字段应该如何分配，也是数据库设计的重要内容。

**MySQL 穿插内容：** JSON 与 JSONB 的区别、自增主键设计、约束机制。

### 第三阶段：索引与 SQL 查询优化

**重要程度：★★★★★｜数据库面试核心**

这是整个数据库学习中最重要的阶段之一。

不仅需要知道如何创建索引，还需要理解数据库为什么使用索引、查询为什么会变慢、如何进行性能分析。

| 章节 | 学习内容 |
|--------|--------|
| 3.1 索引的本质 | 为什么索引能够加速查询 |
| 3.2 B 树与 B+ 树 | 数据库索引的设计原因 |
| 3.3 PostgreSQL 索引类型 | B-tree、Hash、GIN、GiST、BRIN |
| 3.4 单列索引与联合索引 | 多字段查询优化 |
| 3.5 最左前缀原则 | 联合索引的使用机制与局限 |
| 3.6 覆盖索引 | Index Only Scan、INCLUDE |
| 3.7 部分索引与表达式索引 | PostgreSQL 特色索引 |
| 3.8 索引无法有效使用 | 类型转换、函数、模糊查询、选择性 |
| 3.9 查询执行计划 | EXPLAIN、EXPLAIN ANALYZE |
| 3.10 查询执行方式 | Seq Scan、Index Scan、Bitmap Scan |
| 3.11 JOIN 执行原理 | Nested Loop、Hash Join、Merge Join |
| 3.12 分页优化 | OFFSET 分页与游标分页 |
| 3.13 慢 SQL 排查 | 查询计划、统计信息、索引优化 |

结合 AgentHub 的实际查询场景：

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = 1001
  AND status = 'running'
ORDER BY created_at DESC
LIMIT 20;
```

如何针对这条 SQL 设计索引？

```sql
CREATE INDEX idx_agent_runs_query
ON agent_runs (
    tenant_id,
    status,
    created_at DESC
);
```

随后通过执行计划判断索引是否真正发挥作用。

```sql
EXPLAIN ANALYZE
SELECT ...;
```

##### PostgreSQL 与 MySQL 的重点区别

| 知识点 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 表数据组织 | Heap Table 堆表 | 聚簇索引组织 |
| 普通索引定位 | 指向堆表中的元组位置 | 通常保存主键值 |
| 覆盖查询 | Index Only Scan | 覆盖索引 |
| JSON 索引 | GIN 等 | 生成列、函数索引等 |
| 联合索引 | 需要结合查询计划与索引机制判断 | 最左前缀原则是常见考点 |

这一阶段会重点讲清楚聚簇索引、非聚簇索引、回表、覆盖索引等 MySQL 高频面试概念，以及它们在 PostgreSQL 中的对应机制。

### 第四阶段：事务、锁与 MVCC

**重要程度：★★★★★｜数据库原理最核心的部分**

这一阶段将与之前学习的 Redis 原子操作、分布式锁和幂等性形成完整的知识体系。

| 章节 | 学习内容 |
|--------|--------|
| 4.1 数据库事务 | BEGIN、COMMIT、ROLLBACK |
| 4.2 ACID | 原子性、一致性、隔离性、持久性 |
| 4.3 并发事务问题 | 脏读、不可重复读、幻读、更新丢失 |
| 4.4 事务隔离级别 | 四种标准隔离级别 |
| 4.5 MVCC | 多版本并发控制 |
| 4.6 PostgreSQL MVCC | xmin、xmax、事务快照、元组版本 |
| 4.7 MySQL MVCC | Undo Log、Read View |
| 4.8 数据库锁 | 表锁、行锁、共享锁、排他锁 |
| 4.9 乐观锁与悲观锁 | version 字段、SELECT FOR UPDATE |
| 4.10 死锁 | 产生原因、检测与解决 |
| 4.11 原子条件更新 | UPDATE WHERE、RETURNING |
| 4.12 任务并发领取 | FOR UPDATE SKIP LOCKED |
| 4.13 数据库幂等性 | 唯一约束、UPSERT、事务 |

重点理解数据库如何在多个用户同时读写数据的情况下保证正确性。

|  |  |
|---|---|
|  |  |
|  |  |
|  |  |


结合你的项目，这部分尤其重要：

```sql
UPDATE agent_runs
SET status = 'running',
    worker_id = 'worker_01'
WHERE id = 1001
  AND status = 'pending'
RETURNING id;
```

这条 SQL 可以原子地完成任务状态检查与执行资格领取。

后续会详细讨论为什么有些场景直接使用数据库原子更新，比额外引入 Redis 分布式锁更加合适。

##### PostgreSQL 与 MySQL 重点对比

| 知识点 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 默认隔离级别 | Read Committed | Repeatable Read |
| MVCC 实现 | 表中保留元组版本 | Undo Log 保存历史版本 |
| 历史版本清理 | VACUUM | Purge |
| 可串行化隔离 | SSI | 主要通过锁机制 |
| 幻读处理 | 快照机制、SSI 等 | MVCC、Next-Key Lock 等 |

这将是整个课程中原理讲解最深入的一个阶段。

### 第五阶段：数据库存储、日志与高可用

**重要程度：★★★★☆｜原理与面试补充**

主要理解数据库如何存储数据，以及如何在服务器宕机后恢复数据。

| 章节 | 学习内容 |
|--------|--------|
| 5.1 数据库存储结构 | Page、Tuple、Heap Table |
| 5.2 PostgreSQL 进程模型 | 客户端连接与后端进程 |
| 5.3 数据库缓冲区 | Shared Buffers、Page Cache |
| 5.4 WAL 日志 | Write-Ahead Logging |
| 5.5 Checkpoint | 检查点与故障恢复 |
| 5.6 VACUUM | 死元组清理与空间复用 |
| 5.7 Autovacuum | 自动清理机制 |
| 5.8 ANALYZE | 查询优化器统计信息 |
| 5.9 主从复制 | 流复制、同步与异步复制 |
| 5.10 数据库备份 | pg_dump、基础备份、PITR |
| 5.11 高可用与扩展 | 读写分离、故障转移 |
| 5.12 分区与分库分表 | 理解适用场景即可 |

核心知识框架：

```mermaid
flowchart TD
    n1["PostgreSQL 存储体系"]
    n2["Shared Buffers"]
    n1 --> n2
    n3["内存数据页"]
    n2 --> n3
    n4["Data Files"]
    n1 --> n4
    n5["持久化数据"]
    n4 --> n5
    n6["WAL"]
    n1 --> n6
    n7["预写日志与故障恢复"]
    n6 --> n7
    n8["Checkpoint"]
    n1 --> n8
    n9["控制恢复范围"]
    n8 --> n9
    n10["VACUUM"]
    n1 --> n10
    n11["清理历史版本"]
    n10 --> n11
```

##### MySQL 重点补充

| 日志机制 | 核心作用 |
|--------|--------|
| Redo Log | 崩溃恢复 |
| Undo Log | 事务回滚与 MVCC |
| Binlog | 复制与增量恢复 |
| PostgreSQL WAL | 崩溃恢复、物理复制等 |

重点理解不同日志为什么存在、分别解决什么问题，不需要研究日志的二进制格式。

VACUUM、WAL 和 MVCC 是 PostgreSQL 区别于传统 MySQL 八股学习的重点。

### 第六阶段：Python、SQLAlchemy 与 FastAPI 数据库开发

**重要程度：★★★★★｜直接服务于项目开发**

这一阶段偏工程实践，对于你的就业方向非常重要。

| 章节 | 学习内容 |
|--------|--------|
| 6.1 Python 数据库驱动 | psycopg、asyncpg |
| 6.2 ORM 基本原理 | 对象关系映射 |
| 6.3 SQLAlchemy | Core 与 ORM |
| 6.4 Model 定义 | 数据表、字段、约束、关系 |
| 6.5 Engine 与 Session | 数据库连接和会话管理 |
| 6.6 CRUD 操作 | 查询、创建、修改、删除 |
| 6.7 Session 生命周期 | commit、flush、rollback、close |
| 6.8 异步数据库访问 | AsyncEngine、AsyncSession |
| 6.9 FastAPI 集成 | Depends、数据库依赖注入 |
| 6.10 数据库连接池 | 连接复用、连接耗尽、超时 |
| 6.11 Alembic | 数据库迁移与版本管理 |
| 6.12 ORM 性能问题 | N+1 查询、懒加载、预加载 |
| 6.13 SQL 注入 | 参数化查询与安全控制 |
| 6.14 项目代码架构 | Repository、Service、Transaction |

典型的 Python 后端数据库架构：

```mermaid
flowchart TD
    n1["FastAPI Router"]
    n2["Pydantic Schema"]
    n3["Service 业务层"]
    n4["Repository 数据访问层"]
    n5["SQLAlchemy ORM"]
    n6["数据库驱动"]
    n7["PostgreSQL"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```

这里会重点讲清楚一些实际开发中经常遇到的概念：

| 概念 | 需要理解的问题 |
|--------|--------|
| Engine | 为什么通常在应用级复用 |
| Session | 为什么不能随意跨请求共享 |
| flush | 为什么执行了 SQL，但事务还没提交 |
| commit | 什么时候真正提交事务 |
| rollback | 异常发生后如何恢复会话 |
| ORM | 如何将 Python 对象映射到数据库 |
| Migration | 如何在项目迭代中修改数据库结构 |
| N+1 | 为什么 ORM 可能产生大量额外查询 |

这一阶段将直接串联我们之前学习的 Python、FastAPI、Pydantic 和后端架构知识。

### 第七阶段：AI Agent 项目实战与综合面试

**重要程度：★★★★★｜形成完整工程能力**

最后一个阶段不再大量学习新概念，而是将 PostgreSQL、Redis、FastAPI、消息队列和 Agent 工程整合起来。

| 章节 | 学习内容 |
|--------|--------|
| 7.1 Agent 数据模型 | Agent、Run、Session、ToolCall |
| 7.2 RAG 数据管理 | 文档元数据、知识库、索引版本 |
| 7.3 Agent 记忆存储 | 对话历史、长期记忆、JSONB |
| 7.4 pgvector | 向量存储、相似度检索及索引 |
| 7.5 向量数据库选型 | PostgreSQL + pgvector 与 Qdrant |
| 7.6 评测数据管理 | Dataset、Run、Case、Result、Metric |
| 7.7 执行证据与审计 | 审批、工具执行记录、证据核验 |
| 7.8 可靠任务调度 | Outbox、Worker、事务、幂等 |
| 7.9 Redis 与数据库协同 | 缓存一致性、运行状态、故障恢复 |
| 7.10 多租户与权限 | 数据隔离、RLS、权限约束 |
| 7.11 数据库性能排查 | 慢查询、锁等待、连接池、监控 |
| 7.12 综合面试 | 系统设计与结构化表达 |

最终形成如下系统架构：

|  |  |
|---|---|
|  |  |
|  |  |
|  |  |
|  |  |


结合你已经做过的 AgentHub 评测体系、工具执行控制、证据核验和 Interview-Forge 在线判题系统，这一阶段将重点讨论真实业务中的数据一致性、状态管理与执行可靠性。

### 整体学习优先级

| 阶段 | 学习模块 | 重要程度 | 学习深度 |
|--------|--------|--------|--------|
| 01 | SQL 与数据库基础 | ★★★★★ | 熟练使用 |
| 02 | 数据库设计与建模 | ★★★★★ | 能够独立设计 |
| 03 | 索引与查询优化 | ★★★★★ | 理解原理、能够优化 |
| 04 | 事务、锁与 MVCC | ★★★★★ | 重点深入 |
| 05 | 存储、日志与高可用 | ★★★★☆ | 理解核心原理 |
| 06 | SQLAlchemy 与 FastAPI | ★★★★★ | 熟练开发 |
| 07 | Agent 项目实战 | ★★★★★ | 综合系统设计 |

其中，**第三、第四、第六阶段是整个课程的重中之重**，分别对应查询性能、数据正确性和工程开发能力。

### PostgreSQL 与 MySQL 如何一起学习？

我建议采用主线学习与横向对比相结合的方式。

```mermaid
flowchart TD
    n1["关系型数据库通用知识"]
    n2["SQL"]
    n1 --> n2
    n3["数据建模"]
    n1 --> n3
    n4["索引"]
    n1 --> n4
    n5["事务与锁"]
    n1 --> n5
    n6["MVCC"]
    n1 --> n6
    n7["查询优化"]
    n1 --> n7
    n8["ORM"]
    n1 --> n8
    n9["PostgreSQL（主线）"]
    n8 --> n9
    n10["JSONB"]
    n9 --> n10
    n11["GIN索引"]
    n9 --> n11
    n12["Heap Table"]
    n9 --> n12
    n13["WAL"]
    n9 --> n13
    n14["VACUUM"]
    n9 --> n14
    n15["RETURNING"]
    n9 --> n15
    n16["pgvector"]
    n9 --> n16
    n17["MySQL（面试补充）"]
    n8 --> n17
    n18["InnoDB"]
    n17 --> n18
    n19["聚簇索引"]
    n17 --> n19
    n20["回表"]
    n17 --> n20
    n21["Undo Log"]
    n17 --> n21
    n22["Redo Log"]
    n17 --> n22
    n23["Binlog"]
    n17 --> n23
    n24["Read View"]
    n17 --> n24
    n25["Next-Key Lock"]
    n17 --> n25
```

这样既能够真正学会自己项目使用的 PostgreSQL，又能覆盖互联网企业常见的 MySQL 面试问题。

### 哪些内容暂时不需要深入？

| 内容 | 学习要求 |
|--------|--------|
| PostgreSQL 源码 | 跳过 |
| B+ 树源码实现 | 理解数据结构即可 |
| 复杂存储过程与触发器 | 了解用途 |
| PL/pgSQL 编程 | 暂缓 |
| 数据库内核开发 | 跳过 |
| 大规模分库分表 | 理解设计思想 |
| 复杂主从集群部署 | 了解原理 |
| WAL 二进制格式 | 跳过 |
| DBA 专业运维 | 暂缓 |
| 复杂 SQL 优化器算法 | 理解执行计划即可 |

### 后续统一教学方式

继续沿用 Redis 课程中确定的学习方式：

```mermaid
flowchart TD
    n1["第一部分：纯知识讲解"]
    n2["核心概念"]
    n1 --> n2
    n3["工作原理"]
    n1 --> n3
    n4["设计原因"]
    n1 --> n4
    n5["简短SQL或Python代码"]
    n1 --> n5
    n6["PostgreSQL与MySQL对比"]
    n1 --> n6
    n7["第二部分：结合项目"]
    n8["AgentHub"]
    n7 --> n8
    n9["Interview-Forge"]
    n7 --> n9
    n10["通用AI后端开发"]
    n7 --> n10
    n11["第三部分：高频面试题"]
    n12["结构化面试回答"]
    n11 --> n12
```

每次直接讲完一个完整阶段，重要内容深入一些，次要内容快速带过。正文不穿插面试题，减少防御性表达，统一使用文字、表格、代码和文本框线图。

七个阶段结束后，再进行一次整体查漏补缺，整理一套去重后的 PostgreSQL 与 MySQL 高频面试题。

**最终目标是掌握关系型数据库的通用原理，具备 PostgreSQL 的实际开发能力，同时能够应对 MySQL 相关的主流互联网面试。**

2026/12/13 19:53:23 · gpt-6-2-thinking

## 1. 基础与 SQL

### 本章结构图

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

这一阶段的目标是掌握关系型数据库的基本概念，以及实际项目开发和面试中最常用的 SQL。

PostgreSQL 和 MySQL 的基础 SQL 语法高度相似，因此这一阶段以通用 SQL 为主，涉及数据库特色功能时再进行对比。

学习内容包括：

- 关系型数据库基础与数据类型。
- SQL 增删改查与条件查询。
- 聚合查询与多表关联。
- 子查询、CTE 与窗口函数。
- NULL 值与 SQL 执行顺序。
- PostgreSQL 特色语法：RETURNING、ON CONFLICT。
- 分页、统计与项目应用。

### 第一部分：核心知识学习

#### 一、关系型数据库基础

##### 1. 什么是关系型数据库？

关系型数据库以二维表的形式组织数据，通过字段建立不同表之间的关系，并使用 SQL 进行数据查询和管理。

例如 AgentHub 中的智能体与运行记录：

| id | name | user_id |
|---|---|---|
| 1 | ResearchAgent | 1001 |
| 2 | CodingAgent | 1001 |
| 3 | CustomerAgent | 1002 |
| id | agent_id | status |
| 1 | 1 | succeeded |
| 2 | 1 | running |
| 3 | 2 | failed |


通过 `agent_runs.agent_id` 与 `agents.id` 建立关联，就可以查询某个 Agent 的所有运行记录。

这就是关系型数据库中关系的基本含义。

##### 2. PostgreSQL 的组织结构

```mermaid
flowchart TD
    n1["PostgreSQL 实例"]
    n2["Database：agenthub"]
    n1 --> n2
    n3["Schema：public"]
    n2 --> n3
    n4["Table：users"]
    n3 --> n4
    n5["Table：agents"]
    n3 --> n5
    n6["Table：agent_runs"]
    n3 --> n6
    n7["Schema：evaluation"]
    n2 --> n7
    n8["Table：datasets"]
    n7 --> n8
    n9["Table：results"]
    n7 --> n9
    n10["Database：interview_forge"]
    n1 --> n10
    n11["Schema：public"]
    n10 --> n11
    n12["Table：questions"]
    n11 --> n12
    n13["Table：submissions"]
    n11 --> n13
```

| 概念 | 含义 |
|--------|--------|
| Instance | 运行中的数据库服务实例 |
| Database | 独立的逻辑数据库 |
| Schema | 数据库内部的命名空间 |
| Table | 存储数据的二维表 |
| Row | 一条数据记录 |
| Column | 数据记录的某个字段 |
| Primary Key | 唯一标识一条记录 |
| Foreign Key | 建立并约束不同表之间的关联 |

PostgreSQL 中可以通过完整名称访问指定 Schema 下的数据表：

```sql
SELECT * FROM evaluation.results;
```

而 MySQL 中，Schema 和 Database 基本属于同一个概念。

##### 3. SQL 的分类

| 类别 | 含义 | 常见命令 |
|--------|--------|--------|
| DDL | 数据定义语言 | CREATE、ALTER、DROP |
| DML | 数据操作语言 | INSERT、UPDATE、DELETE |
| DQL | 数据查询语言 | SELECT |
| DCL | 数据控制语言 | GRANT、REVOKE |
| TCL | 事务控制语言 | BEGIN、COMMIT、ROLLBACK |

项目开发中使用最多的是 DQL 和 DML，数据库迁移主要涉及 DDL。

#### 二、PostgreSQL 常见数据类型

数据类型决定了数据库如何存储、比较和处理数据。

##### 1. 基础数据类型

| 类型 | 含义 | 项目应用 |
|--------|--------|--------|
| SMALLINT | 小整数，2 字节 | 状态编号 |
| INTEGER / INT | 整数，4 字节 | 次数、数量 |
| BIGINT | 大整数，8 字节 | 大规模数据 ID |
| REAL | 单精度浮点数 | 普通数值 |
| DOUBLE PRECISION | 双精度浮点数 | 评测指标 |
| NUMERIC | 精确十进制数值 | 费用、金额 |
| BOOLEAN | 布尔值 | 是否启用 |
| VARCHAR(n) | 限制长度的字符串 | 用户名 |
| TEXT | 可变长度文本 | Prompt、回答内容 |
| DATE | 日期 | 每日统计 |
| TIMESTAMP | 不带时区语义的时间 | 本地日历时间 |
| TIMESTAMPTZ | 带时区语义的时间 | 任务创建时间 |
| UUID | 通用唯一标识符 | Run ID、Task ID |
| JSONB | 二进制化的 JSON 数据 | 工具参数、模型配置 |
| BYTEA | 二进制数据 | 序列化数据 |

其中有几个类型值得重点理解。

##### 2. INTEGER、BIGINT 与 UUID

INTEGER 的有符号取值范围约为正负 21 亿，BIGINT 的范围则大得多。

UUID 是一种 128 位的标识符，例如：

```text
550e8400-e29b-41d4-a716-446655440000
```

| 对比 | BIGINT | UUID |
|--------|--------|--------|
| 存储大小 | 8 字节 | 16 字节 |
| 可读性 | 较好 | 较差 |
| 索引空间 | 较小 | 较大 |
| 分布式生成 | 需要生成策略 | 比较方便 |
| 常见用途 | 普通业务主键 | 跨系统任务与运行标识 |

PostgreSQL 可以使用 Identity Column 实现自增主键：

```sql
id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
```

UUID 主键可以这样定义：

```sql
id UUID PRIMARY KEY DEFAULT gen_random_uuid()
```

MySQL 常见的自增主键写法：

```sql
id BIGINT AUTO_INCREMENT PRIMARY KEY
```

主键选型会在第二阶段详细学习。

##### 3. VARCHAR 和 TEXT

```sql
username VARCHAR(50)

description TEXT
```

在 PostgreSQL 中，VARCHAR 和 TEXT 的存储机制及性能基本相同。

两者最主要的区别是 VARCHAR 可以限制字符串最大长度。

因此对于 Agent 项目：

| 字段 | 推荐类型 |
|--------|--------|
| 用户名 | VARCHAR(50) |
| Agent 名称 | VARCHAR(100) |
| Prompt | TEXT |
| 模型回答 | TEXT |
| 工具执行日志 | TEXT |
| 文档内容 | TEXT |

VARCHAR(100) 并不会为每条记录固定分配 100 个字符的存储空间。

##### 4. NUMERIC 和浮点数

浮点数使用二进制近似表示小数，因此可能存在精度误差。

```python
print(0.1 + 0.2)
# 0.30000000000000004
```

PostgreSQL 的 NUMERIC 可以进行精确十进制计算：

```sql
price NUMERIC(12, 4)
```

其中 12 表示总有效数字位数，4 表示小数位数。

对于 AgentHub：



```mermaid
flowchart TD
    n1["评测得分、召回率、nDCG DOUBLE PRECISION"]
    n2["Token调用费用、账户余额 NUMERIC"]
    n3["Token数量、工具调用次数 INTEGER / BIGINT"]
    n1 --> n2
    n2 --> n3
```



##### 5. TIMESTAMP 和 TIMESTAMPTZ

这是实际开发中比较容易出错的地方。

| 类型 | 时间语义 |
|--------|--------|
| TIMESTAMP | 保存日期和时间，不表示具体时区 |
| TIMESTAMPTZ | 表示时间轴上的确定时刻，根据会话时区显示 |

例如：

```sql
created_at TIMESTAMPTZ DEFAULT NOW()
```

对于任务创建时间、工具执行时间、审批时间、用户登录时间，通常推荐使用 TIMESTAMPTZ。

PostgreSQL 内部会统一处理对应的时间点，查询时根据会话时区显示，不会保留原始输入的时区名称。

##### 6. JSON 与 JSONB

AI Agent 项目中经常存在结构不固定的数据。

例如工具调用参数：

```json
{
    "tool": "search",
    "arguments": {
        "query": "Redis",
        "top_k": 10
    }
}
```

传统关系型字段不方便直接描述所有可能的参数结构，因此 PostgreSQL 提供 JSON 和 JSONB 类型。

| 对比 | JSON | JSONB |
|--------|--------|--------|
| 存储方式 | 保留原始 JSON 文本 | 解析后的二进制化结构 |
| 写入开销 | 较低 | 需要解析转换 |
| 查询效率 | 通常较低 | 通常较高 |
| 保留原始格式 | 支持 | 不保留空白、键顺序等 |
| 索引支持 | 相对有限 | 支持 GIN 等索引 |

对于需要查询、筛选和索引的 Agent 参数及模型配置，通常优先考虑 JSONB。

详细的 JSONB 查询和数据建模放在第二阶段。

#### 三、SQL 基本操作：CRUD

CRUD 是后端开发最基础的四类操作。



```mermaid
flowchart TD
    n1["C：Create 创建数据 INSERT"]
    n2["R：Read 查询数据 SELECT"]
    n3["U：Update 更新数据 UPDATE"]
    n4["D：Delete 删除数据 DELETE"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



下面统一以 Agent 运行记录表作为示例。

##### 1. 创建数据表

```sql
CREATE TABLE agent_runs (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    agent_id BIGINT NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    token_usage INTEGER DEFAULT 0,
    duration_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

数据表中的主键、约束和表关系会在下一阶段进一步展开。

##### 2. INSERT：插入数据

```sql
INSERT INTO agent_runs (agent_id, status)
VALUES (1, 'pending');
```

批量插入：

```sql
INSERT INTO agent_runs (agent_id, status)
VALUES
    (1, 'pending'),
    (2, 'running'),
    (3, 'pending');
```

没有显式提供的字段，可以使用定义好的默认值。

##### 3. SELECT：查询数据

```sql
SELECT id, agent_id, status
FROM agent_runs;
```

查询全部字段：

```sql
SELECT *
FROM agent_runs;
```

实际项目中，对于字段较多的表，优先查询真正需要的字段，减少数据库读取、网络传输和对象序列化的开销。

##### 4. UPDATE：更新数据

```sql
UPDATE agent_runs
SET status = 'succeeded',
    token_usage = 1500
WHERE id = 1;
```

数据库也支持在原有数值基础上直接计算：

```sql
UPDATE agent_runs
SET token_usage = token_usage + 500
WHERE id = 1;
```

这种更新方式可以避免应用层先读取旧值、再计算和写回造成的并发更新丢失。

它与 Redis 的 `INCRBY` 在原子计数方面具有相似的设计思想。

##### 5. DELETE：删除数据

```sql
DELETE FROM agent_runs
WHERE id = 1;
```

删除表中的全部记录：

```sql
DELETE FROM agent_runs;
```

数据库中还有两个容易混淆的命令。

| 命令 | 作用 | 是否保留表结构 |
|--------|--------|--------|
| DELETE | 删除指定或全部记录 | 是 |
| TRUNCATE | 快速清空整张表 | 是 |
| DROP TABLE | 删除整张表 | 否 |

在 PostgreSQL 中，DELETE、TRUNCATE 和常见的 DROP TABLE 操作均可以在事务中回滚。而 MySQL 的 TRUNCATE 和 DROP TABLE 通常涉及隐式事务提交。

#### 四、条件查询、排序与分页

##### 1. WHERE 条件查询

```sql
SELECT *
FROM agent_runs
WHERE status = 'running'
  AND agent_id = 1;
```

常见条件：

| 运算符 | 作用 |
|--------|--------|
| `=`、`!=` | 等于、不等于 |
| `>`、`>=`、`<`、`<=` | 大小比较 |
| `BETWEEN ... AND ...` | 区间范围 |
| `IN (...)` | 集合匹配 |
| `LIKE` / `ILIKE` | 模式匹配（ILIKE 不区分大小写） |
| `IS NULL` / `IS NOT NULL` | 空值判断 |

```

```
##### 2. LIKE 与 ILIKE

```sql
SELECT *
FROM agents
WHERE name LIKE 'Research%';
```

通配符含义：



%    匹配任意数量的字符 _    匹配单个字符



PostgreSQL 还支持 ILIKE，实现不区分大小写的模式匹配。

```sql
SELECT *
FROM agents
WHERE name ILIKE '%research%';
```

MySQL 的 LIKE 是否区分大小写，通常取决于字段使用的排序规则。

##### 3. ORDER BY 排序

```sql
SELECT *
FROM agent_runs
ORDER BY created_at DESC, id DESC;
```

- ASC：升序，默认方式。
- DESC：降序。

支持按照多个字段排序。当第一排序字段相同时，使用第二个字段决定顺序。

对于时间相同的记录，加入唯一 ID 排序，可以使分页结果具有稳定的顺序。

##### 4. LIMIT 与 OFFSET

查询第一页，每页 20 条：

```sql
SELECT *
FROM agent_runs
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
```

查询第二页：

```sql
SELECT *
FROM agent_runs
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;
```

通用分页计算：

```python
offset = (page - 1) * page_size
```

OFFSET 越大，数据库可能需要扫描和跳过的数据越多。对于大量历史记录，可以采用基于游标的分页方式，这部分放到第三阶段。

##### 5. DISTINCT 去重

查询所有出现过的任务状态：

```sql
SELECT DISTINCT status
FROM agent_runs;
```

查询运行过的 Agent 数量：

```sql
SELECT COUNT(DISTINCT agent_id)
FROM agent_runs;
```

DISTINCT 会根据所查询字段的组合进行去重，而不是单独对每个字段去重。

#### 五、聚合查询：GROUP BY 与 HAVING

聚合查询主要用于数据统计、报表生成和指标分析，在 AgentHub 评测系统中非常实用。

##### 1. 常见聚合函数

| 函数 | 作用 |
|--------|--------|
| COUNT | 统计数量 |
| SUM | 求和 |
| AVG | 求平均值 |
| MAX | 求最大值 |
| MIN | 求最小值 |
| STRING_AGG | 将多个字符串合并 |
| ARRAY_AGG | 将多个值聚合为数组 |

例如统计 Agent 运行情况：

```sql
SELECT
    COUNT(*) AS total_runs,
    SUM(token_usage) AS total_tokens,
    AVG(duration_ms) AS avg_duration,
    MAX(duration_ms) AS max_duration
FROM agent_runs;
```

AS 用于给查询结果设置别名。

##### 2. GROUP BY 分组统计

如果希望统计每个 Agent 的运行情况，而不是所有 Agent 的整体情况，就需要进行分组。

```sql
SELECT
    agent_id,
    COUNT(*) AS total_runs,
    SUM(token_usage) AS total_tokens
FROM agent_runs
GROUP BY agent_id;
```

执行逻辑：



```mermaid
flowchart TD
    n1["原始运行记录"]
    n2["├ Agent 1：运行A、运行B、运行C"]
    n3["├ Agent 2：运行D、运行E"]
    n4["└ Agent 3：运行F"]
    n5["GROUP BY"]
    n6["Agent 1：3次运行"]
    n7["Agent 2：2次运行"]
    n8["Agent 3：1次运行"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



GROUP BY 会将多条记录聚合为每组一条结果。

##### 3. HAVING：对分组结果进行过滤

查询运行次数超过 100 次的 Agent：

```sql
SELECT
    agent_id,
    COUNT(*) AS total_runs
FROM agent_runs
GROUP BY agent_id
HAVING COUNT(*) > 100;
```

WHERE 与 HAVING 的区别：

| 对比 | WHERE | HAVING |
|--------|--------|--------|
| 过滤对象 | 原始数据行 | 分组后的结果 |
| 执行时机 | 分组之前 | 分组之后 |
| 能否直接使用当前层聚合函数 | 否 | 可以 |

两者可以同时使用：

```sql
SELECT
    agent_id,
    COUNT(*) AS successful_runs
FROM agent_runs
WHERE status = 'succeeded'
GROUP BY agent_id
HAVING COUNT(*) > 10;
```

执行顺序：



```mermaid
flowchart TD
    n1["WHERE：只保留成功的运行记录"]
    n2["GROUP BY：按照Agent分组"]
    n3["COUNT：统计每组运行次数"]
    n4["HAVING：只保留次数大于10的组"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



##### 4. PostgreSQL 的 FILTER 聚合语法

这是 PostgreSQL 中非常实用的一个功能。

例如同时统计任务总数、成功数、失败数和成功率：

```sql
SELECT
    COUNT(*) AS total,

    COUNT(*) FILTER (
        WHERE status = 'succeeded'
    ) AS succeeded,

    COUNT(*) FILTER (
        WHERE status = 'failed'
    ) AS failed,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'succeeded'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS success_rate

FROM agent_runs;
```

在 MySQL 中，通常使用 CASE WHEN 实现条件聚合：

```sql
SELECT
    COUNT(*) AS total,
    SUM(
        CASE WHEN status = 'succeeded'
             THEN 1 ELSE 0
        END
    ) AS succeeded
FROM agent_runs;
```

这种统计方式可以直接用于 AgentHub 的任务成功率、工具调用成功率和评测结果分析。

#### 六、多表查询：JOIN

JOIN 是关系型数据库最重要的能力之一，用于根据关联条件将多个表的数据组合起来。

假设存在以下两张表：

```text
agents

id    name
────────────────────
1     ResearchAgent
2     CodingAgent
3     CustomerAgent

agent_runs

id    agent_id    status
────────────────────────────
101   1           succeeded
102   1           failed
103   2           running
```

##### 1. INNER JOIN：内连接

只保留两张表中能够匹配的数据。

```sql
SELECT
    a.name,
    r.id AS run_id,
    r.status
FROM agents AS a
INNER JOIN agent_runs AS r
    ON a.id = r.agent_id;
```

结果：

```text
name              run_id    status
────────────────────────────────────
ResearchAgent     101       succeeded
ResearchAgent     102       failed
CodingAgent       103       running
```

CustomerAgent 没有运行记录，因此不会出现在结果中。

##### 2. LEFT JOIN：左连接

保留左表的全部记录，即使右表没有匹配的数据。

```sql
SELECT
    a.name,
    r.id AS run_id,
    r.status
FROM agents AS a
LEFT JOIN agent_runs AS r
    ON a.id = r.agent_id;
```

结果：

```text
name              run_id    status
────────────────────────────────────
ResearchAgent     101       succeeded
ResearchAgent     102       failed
CodingAgent       103       running
CustomerAgent     NULL      NULL
```

例如查询所有 Agent 及其运行次数，包括从未执行过的 Agent：

```sql
SELECT
    a.id,
    a.name,
    COUNT(r.id) AS run_count
FROM agents AS a
LEFT JOIN agent_runs AS r
    ON a.id = r.agent_id
GROUP BY a.id, a.name;
```

##### 3. 五种常见 JOIN

| 类型 | 含义 |
|--------|--------|
| INNER JOIN | 只保留两侧匹配的数据 |
| LEFT JOIN | 保留左表全部数据 |
| RIGHT JOIN | 保留右表全部数据 |
| FULL OUTER JOIN | 保留两侧全部数据 |
| CROSS JOIN | 两张表的笛卡尔积 |



INNER JOIN：匹配部分

LEFT JOIN：左表全部 + 右表匹配部分

RIGHT JOIN：右表全部 + 左表匹配部分

FULL JOIN：两张表全部

CROSS JOIN：左表每行 × 右表每行



PostgreSQL 原生支持 FULL OUTER JOIN，MySQL 则通常需要通过 LEFT JOIN 和 UNION 等方式组合实现。

实际开发中重点掌握 INNER JOIN 和 LEFT JOIN。

##### 4. ON 和 WHERE 的区别

对于 INNER JOIN，很多过滤条件放在 ON 或 WHERE 中，结果通常相同。

但对于 LEFT JOIN，两者可能产生不同结果。

例如查询所有 Agent 以及它们成功的运行记录。

正确的写法：

```sql
SELECT a.name, r.status
FROM agents AS a
LEFT JOIN agent_runs AS r
    ON a.id = r.agent_id
    AND r.status = 'succeeded';
```

这样可以保留没有成功运行记录的 Agent。

如果改为：

```sql
SELECT a.name, r.status
FROM agents AS a
LEFT JOIN agent_runs AS r
    ON a.id = r.agent_id
WHERE r.status = 'succeeded';
```

WHERE 会过滤掉右表为 NULL 的结果，使这个查询在效果上接近 INNER JOIN。

**ON 决定数据如何匹配，WHERE 决定连接后的哪些结果应该保留。**

##### 5. 多表关联导致的重复统计

假设一个 Agent 有 3 条运行记录、4 条工具配置记录。

如果同时连接这两张一对多关系的表：

```text
Agent
  ├── 3条运行记录
  └── 4条工具配置记录

直接JOIN后：
3 × 4 = 12条组合记录
```

此时直接 `COUNT(*)` 可能得到错误的统计结果。

常见解决方法是先分别聚合两个子表，再进行 JOIN，或者根据实际统计目标使用 `COUNT(DISTINCT ...)`。

这在 Agent 评测指标统计和数据看板开发中非常重要。

#### 七、子查询、EXISTS 与 CTE

##### 1. 子查询

子查询就是在一条 SQL 中嵌套另一条 SQL。

例如查询 Token 消耗高于平均值的 Agent 运行记录：

```sql
SELECT *
FROM agent_runs
WHERE token_usage > (
    SELECT AVG(token_usage)
    FROM agent_runs
);
```

可以理解为：



```mermaid
flowchart TD
    n1["先计算所有运行的平均Token消耗"]
    n2["使用平均值筛选原始运行记录"]
    n1 --> n2
```



##### 2. IN 子查询

查询至少存在一条失败记录的 Agent：

```sql
SELECT *
FROM agents
WHERE id IN (
    SELECT agent_id
    FROM agent_runs
    WHERE status = 'failed'
);
```

##### 3. EXISTS 子查询

EXISTS 用于判断子查询是否存在至少一条记录。

```sql
SELECT *
FROM agents AS a
WHERE EXISTS (
    SELECT 1
    FROM agent_runs AS r
    WHERE r.agent_id = a.id
      AND r.status = 'failed'
);
```

查询从未运行过的 Agent：

```sql
SELECT *
FROM agents AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM agent_runs AS r
    WHERE r.agent_id = a.id
);
```

| 对比 | IN | EXISTS |
|--------|--------|--------|
| 核心语义 | 判断值是否属于集合 | 判断记录是否存在 |
| 常见用途 | 多个候选值匹配 | 关联记录存在性判断 |
| 性能 | 取决于执行计划 | 取决于执行计划 |

现代数据库优化器可以对两者进行多种转换，因此不能简单认为 EXISTS 永远比 IN 快。

##### 4. CTE：公共表表达式

CTE（Common Table Expression）通过 WITH 定义一个可在当前 SQL 中引用的命名查询结果。

例如统计每个 Agent 的运行次数，再筛选运行次数超过 100 的 Agent。

```sql
WITH run_stats AS (
    SELECT
        agent_id,
        COUNT(*) AS total_runs,
        AVG(token_usage) AS avg_tokens
    FROM agent_runs
    GROUP BY agent_id
)

SELECT *
FROM run_stats
WHERE total_runs > 100;
```

CTE 的核心优势是可以将复杂 SQL 拆成多个逻辑步骤。



```mermaid
flowchart TD
    n1["WITH"]
    n2["├ 第一步：筛选有效评测结果"]
    n3["├ 第二步：统计各类指标"]
    n4["├ 第三步：计算模型平均得分"]
    n5["└ SELECT：生成最终报表"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



CTE 并不是一张真实创建的临时表，数据库优化器可以根据具体情况选择内联或者物化中间结果。

PostgreSQL 和现代 MySQL 都支持 CTE。

另外，CTE 支持递归查询，可以用于组织树、任务依赖树等层级数据。现阶段理解用途即可。

##### 5. UNION 与 UNION ALL

JOIN 是横向合并数据字段，而 UNION 是纵向合并查询结果。

```sql
SELECT name FROM research_agents

UNION ALL

SELECT name FROM coding_agents;
```

| 操作 | 作用 |
|--------|--------|
| JOIN | 将关联记录的字段横向组合 |
| UNION | 合并两组结果并去重 |
| UNION ALL | 合并两组结果，不去重 |

当业务不需要去重时，优先使用 UNION ALL，减少额外的去重开销。

#### 八、窗口函数（Window Function）

窗口函数是 SQL 进阶查询中最值得学习的内容之一，特别适合排行榜、评测统计和时间序列分析。

##### 1. 窗口函数与 GROUP BY 的区别

GROUP BY 会将多条数据聚合为每组一条结果。

窗口函数则可以在保留原始数据行的同时，计算分组统计结果。



原始数据：

Agent      得分 A          90 A          80 B          70

GROUP BY 后：

A          平均85 B          平均70

窗口函数计算后：

A          90          平均85 A          80          平均85 B          70          平均70



对应 SQL：

```sql
SELECT
    agent_id,
    score,
    AVG(score) OVER (
        PARTITION BY agent_id
    ) AS avg_score
FROM evaluation_results;
```

其中：



OVER：定义窗口计算规则

PARTITION BY：按照指定字段划分窗口

ORDER BY：定义窗口内部顺序



##### 2. 排名函数

| 函数 | 排名方式 |
|--------|--------|
| ROW_NUMBER | 每行分配唯一序号 |
| RANK | 并列排名，后续名次跳跃 |
| DENSE_RANK | 并列排名，后续名次连续 |

假设有四个评测得分：

| 得分 | ROW_NUMBER | RANK | DENSE_RANK |
|--------|--------|--------|--------|
| 95 | 1 | 1 | 1 |
| 90 | 2 | 2 | 2 |
| 90 | 3 | 2 | 2 |
| 80 | 4 | 4 | 3 |

SQL 实现：

```sql
SELECT
    agent_id,
    score,
    RANK() OVER (
        ORDER BY score DESC
    ) AS ranking
FROM evaluation_results;
```

##### 3. 分组 TopK

这是 SQL 笔试中非常高频的一类问题。

例如查询每个 Agent 最近三条运行记录：

```sql
WITH ranked_runs AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY agent_id
            ORDER BY created_at DESC, id DESC
        ) AS rn
    FROM agent_runs
)

SELECT *
FROM ranked_runs
WHERE rn <= 3;
```

这里先对每个 Agent 的记录分别编号，再选择每组前三条记录。

##### 4. LAG 和 LEAD

用于访问窗口内前一行或者后一行的数据。

例如统计模型评测得分相较上一次的变化：

```sql
SELECT
    agent_id,
    score,
    score - LAG(score) OVER (
        PARTITION BY agent_id
        ORDER BY created_at, id
    ) AS score_change
FROM evaluation_results;
```

常见应用包括模型版本效果比较、每日指标变化、历史运行性能分析。

对于当前学习阶段，重点掌握 `ROW_NUMBER`、`RANK`、`DENSE_RANK` 和 `PARTITION BY` 即可。

#### 九、NULL、CASE WHEN 与 COALESCE

##### 1. NULL 是什么？

NULL 表示未知、缺失或不存在的值。



NULL 不等于 0

NULL 不等于空字符串

NULL 不等于 FALSE



SQL 中的逻辑运算具有三种结果：

```text
TRUE

FALSE

UNKNOWN
```

例如：

```sql
NULL = NULL
```

结果为 UNKNOWN，而不是 TRUE。

因此判断空值应使用：

```sql
SELECT *
FROM agent_runs
WHERE duration_ms IS NULL;
```

而不是：

```sql
WHERE duration_ms = NULL;
```

WHERE 只保留条件判断结果为 TRUE 的数据行。

PostgreSQL 还支持 `IS DISTINCT FROM` 和 `IS NOT DISTINCT FROM`，用于包含 NULL 在内的安全比较。

##### 2. COUNT(*)、COUNT(1) 和 COUNT(column)

假设某个字段存在以下数据：

```mermaid
flowchart TD
    n1["token_usage"]
    n2["100"]
    n3["200"]
    n4["NULL"]
    n5["300"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

| SQL | 结果 |
|--------|--------|
| COUNT(*) | 4 |
| COUNT(1) | 4 |
| COUNT(token_usage) | 3 |
| COUNT(DISTINCT token_usage) | 3 |

COUNT(*) 统计数据行数量，COUNT(column) 统计指定字段中非 NULL 的数量。

COUNT(*) 和 COUNT(1) 的语义相同，通常没有值得关注的性能差距。

##### 3. COALESCE：空值替换

COALESCE 返回参数中第一个非 NULL 的值。

```sql
SELECT COALESCE(duration_ms, 0)
FROM agent_runs;
```

例如 SUM 在没有有效数据时可能返回 NULL，可以使用：

```sql
SELECT COALESCE(SUM(token_usage), 0)
FROM agent_runs
WHERE agent_id = 100;
```

##### 4. NULLIF：条件空值

如果两个参数相等，则返回 NULL。

```sql
NULLIF(total, 0)
```

典型用途是避免除零异常。

```sql
SELECT succeeded * 1.0 / NULLIF(total, 0)
FROM evaluation_stats;
```

##### 5. CASE WHEN：条件表达式

CASE WHEN 相当于 SQL 中的条件分支。

```sql
SELECT
    score,
    CASE
        WHEN score >= 90 THEN 'excellent'
        WHEN score >= 60 THEN 'passed'
        ELSE 'failed'
    END AS grade
FROM evaluation_results;
```

条件判断、分级统计和任务状态转换都经常使用 CASE WHEN。

##### 6. NOT IN 遇到 NULL 的问题

例如：

```sql
SELECT *
FROM agents
WHERE id NOT IN (1, 2, NULL);
```

即使某个 Agent 的 ID 为 3，也无法通过该条件，因为与 NULL 的比较会产生 UNKNOWN。

因此，子查询结果可能包含 NULL 时，优先使用 NOT EXISTS，或者显式过滤 NULL。

#### 十、SQL 的逻辑执行顺序

SQL 的书写顺序与逻辑执行顺序并不完全相同。

```sql
SELECT agent_id, COUNT(*) AS total
FROM agent_runs
WHERE status = 'succeeded'
GROUP BY agent_id
HAVING COUNT(*) > 10
ORDER BY total DESC
LIMIT 5;
```

其主要逻辑执行顺序：

```text
1. FROM / JOIN / ON
   确定数据来源与关联关系
            ↓
2. WHERE
   过滤原始记录
            ↓
3. GROUP BY
   对记录分组
            ↓
4. HAVING
   过滤分组结果
            ↓
5. 窗口函数
   计算窗口统计
            ↓
6. SELECT
   计算并选择输出字段
            ↓
7. DISTINCT
   结果去重
            ↓
8. ORDER BY
   排序
            ↓
9. LIMIT / OFFSET
   限制输出范围
```

这可以解释为什么 PostgreSQL 中以下写法会报错：

```sql
SELECT token_usage * 2 AS cost
FROM agent_runs
WHERE cost > 100;
```

因为 WHERE 执行时，SELECT 定义的别名 `cost` 尚不可用。

可以使用子查询：

```sql
SELECT *
FROM (
    SELECT token_usage * 2 AS cost
    FROM agent_runs
) AS t
WHERE cost > 100;
```

ORDER BY 则可以直接使用 SELECT 中的别名。

逻辑执行顺序描述的是 SQL 的语义，实际物理执行顺序由数据库查询优化器决定。

#### 十一、PostgreSQL 特色语法：RETURNING 与 UPSERT

这是 PostgreSQL 项目开发中特别实用的一部分，也能够直接串联之前学习的原子操作和幂等性。

##### 1. RETURNING：返回操作结果

通常插入数据后，我们需要知道新记录的 ID。

传统方式：



```mermaid
flowchart TD
    n1["INSERT 插入数据"]
    n2["获取新生成的ID"]
    n3["SELECT 查询完整记录"]
    n1 --> n2
    n2 --> n3
```



PostgreSQL 可以通过 RETURNING 直接返回插入结果。

```sql
INSERT INTO agent_runs (agent_id, status)
VALUES (1, 'pending')
RETURNING id, status, created_at;
```

UPDATE 同样支持 RETURNING：

```sql
UPDATE agent_runs
SET status = 'succeeded'
WHERE id = 1001
RETURNING id, status;
```

DELETE 也支持：

```sql
DELETE FROM agent_runs
WHERE id = 1001
RETURNING *;
```

RETURNING 可以减少额外的数据库查询，并直接获得本次修改涉及的记录。

##### 2. 原子条件更新

假设多个 Worker 同时尝试领取同一个 Agent 任务。

```sql
UPDATE agent_runs
SET status = 'running'
WHERE id = 1001
  AND status = 'pending'
RETURNING id;
```

执行结果：



```mermaid
flowchart TD
    n1["初始任务状态：pending"]
    n2["Worker A 执行 UPDATE"]
    n3["成功更新"]
    n4["返回 id = 1001"]
    n5["Worker B 执行 UPDATE"]
    n6["状态条件不再满足"]
    n7["返回空结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



数据库可以将状态判断和状态更新合并为一个操作。

这就是实际项目中常用的**原子条件更新**，也是任务状态机、并发领取和乐观锁的实现基础。

##### 3. ON CONFLICT：处理唯一约束冲突

假设用户表的 email 字段具有唯一约束：

```sql
CREATE TABLE users (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email TEXT UNIQUE,
    name TEXT
);
```

正常情况下，重复插入相同邮箱会发生唯一约束冲突。

PostgreSQL 可以使用 ON CONFLICT 处理冲突。

**发生冲突时忽略插入：**

```sql
INSERT INTO users (email, name)
VALUES ('alice@example.com', 'Alice')
ON CONFLICT (email) DO NOTHING;
```

**发生冲突时更新记录：**

```sql
INSERT INTO users (email, name)
VALUES ('alice@example.com', 'Alice')
ON CONFLICT (email)
DO UPDATE SET name = EXCLUDED.name;
```

其中 `EXCLUDED` 表示本次原本准备插入的数据。

##### 4. UPSERT

UPSERT 是 UPDATE 和 INSERT 的组合词。



```mermaid
flowchart TD
    n1["尝试插入记录"]
    n2["├ 记录不存在 INSERT"]
    n3["└ 唯一键冲突 UPDATE"]
    n1 --> n2
    n2 --> n3
```



它可以将判断数据是否存在、插入或者更新交给数据库统一处理。

例如记录用户累计 Token 消耗，假设 `user_id` 具有唯一约束：

```sql
INSERT INTO user_usage (user_id, tokens)
VALUES (1001, 500)

ON CONFLICT (user_id)
DO UPDATE SET
    tokens = user_usage.tokens + EXCLUDED.tokens

RETURNING tokens;
```

这条 SQL 可以在并发情况下安全地完成插入或累加，避免应用层执行 `SELECT → 判断 → INSERT / UPDATE` 时产生竞争。

MySQL 对应的语法是：

```sql
INSERT INTO user_usage (user_id, tokens)
VALUES (1001, 500)
ON DUPLICATE KEY UPDATE
    tokens = tokens + 500;
```

| 功能 | PostgreSQL | MySQL |
|--------|--------|--------|
| 自增主键 | IDENTITY | AUTO_INCREMENT |
| UPSERT | ON CONFLICT DO UPDATE | ON DUPLICATE KEY UPDATE |
| 忽略指定唯一冲突 | ON CONFLICT DO NOTHING | 常用 INSERT IGNORE，语义范围更广 |
| 返回修改后的记录 | RETURNING | 通常通过其他方式获取 |
| 条件聚合 | FILTER | CASE WHEN |
| 不区分大小写匹配 | ILIKE | 依赖排序规则等 |

### 第二部分：结合自己的 AI Agent 项目

#### 十二、AgentHub 评测系统中的 SQL 应用

对于你的 AgentHub，可以从以下几个典型场景理解 SQL 的实际价值。

##### 场景一：统计各个模型的评测表现

假设评测结果表包含：

```mermaid
flowchart TD
    n1["evaluation_results"]
    n2["id"]
    n1 --> n2
    n3["run_id"]
    n1 --> n3
    n4["model_name"]
    n1 --> n4
    n5["test_case_id"]
    n1 --> n5
    n6["score"]
    n1 --> n6
    n7["success"]
    n1 --> n7
    n8["latency_ms"]
    n1 --> n8
    n9["token_usage"]
    n1 --> n9
    n10["created_at"]
    n1 --> n10
```

统计不同模型的任务成功率、平均得分、平均延迟和平均 Token 消耗：

```sql
SELECT
    model_name,
    COUNT(*) AS total_cases,

    ROUND(
        100.0 * COUNT(*) FILTER (WHERE success)
        / COUNT(*), 2
    ) AS success_rate,

    AVG(score) AS avg_score,
    AVG(latency_ms) AS avg_latency,
    AVG(token_usage) AS avg_tokens

FROM evaluation_results
GROUP BY model_name
ORDER BY avg_score DESC;
```

这里结合了聚合函数、分组统计、条件聚合和排序。

##### 场景二：统计 P95 和 P99 延迟

平均延迟容易掩盖少量特别慢的请求，因此性能分析通常还需要计算分位数。

PostgreSQL 提供 `PERCENTILE_CONT`：

```sql
SELECT
    model_name,

    AVG(latency_ms) AS avg_latency,

    PERCENTILE_CONT(0.95)
        WITHIN GROUP (
            ORDER BY latency_ms
        ) AS p95,

    PERCENTILE_CONT(0.99)
        WITHIN GROUP (
            ORDER BY latency_ms
        ) AS p99

FROM evaluation_results
GROUP BY model_name;
```

| 指标 | 作用 |
|--------|--------|
| AVG | 整体平均性能 |
| P50 | 典型请求性能 |
| P95 | 较慢请求的延迟水平 |
| P99 | 长尾请求的延迟水平 |

这种 SQL 可以直接用于评测系统、LLM 网关和 RAG 性能看板。

##### 场景三：统计每日 Token 消耗

```sql
SELECT
    DATE_TRUNC('day', created_at) AS day,
    SUM(token_usage) AS total_tokens
FROM agent_runs
GROUP BY DATE_TRUNC('day', created_at)
ORDER BY day;
```

`DATE_TRUNC` 可以将时间截断到指定粒度，例如小时、天、周、月。跨时区业务需要统一统计所采用的时区。

##### 场景四：防止评测任务重复创建

假设评测任务表具有如下唯一约束：

```sql
UNIQUE (tenant_id, idempotency_key)
```

创建任务：

```sql
INSERT INTO evaluation_runs (
    tenant_id,
    idempotency_key,
    status
)
VALUES (1001, 'eval_request_001', 'pending')

ON CONFLICT (tenant_id, idempotency_key)
DO NOTHING

RETURNING id;
```

通过唯一约束和 ON CONFLICT 实现原子登记。

如果返回结果为空，则可以查询已经存在的任务记录，并根据请求参数和任务状态进行幂等处理。

这与 Redis 阶段学习的 `SET NX` 相互对应。

| 技术 | 实现方式 |
|--------|--------|
| Redis | SET NX |
| PostgreSQL | UNIQUE + ON CONFLICT |
| MySQL | UNIQUE + ON DUPLICATE KEY UPDATE |

#### 十三、Interview-Forge 在线判题系统中的 SQL

假设在线判题提交记录表为：

```mermaid
flowchart TD
    n1["submissions"]
    n2["id"]
    n1 --> n2
    n3["user_id"]
    n1 --> n3
    n4["problem_id"]
    n1 --> n4
    n5["language"]
    n1 --> n5
    n6["status"]
    n1 --> n6
    n7["execution_time_ms"]
    n1 --> n7
    n8["memory_kb"]
    n1 --> n8
    n9["created_at"]
    n1 --> n9
```

| 业务功能 | 对应 SQL 知识 |
|--------|--------|
| 用户提交记录 | WHERE、ORDER BY |
| 题目通过率 | GROUP BY、FILTER |
| 已解决题目数量 | COUNT DISTINCT |
| 最近提交记录 | LIMIT |
| 用户排行榜 | RANK、DENSE_RANK |
| 未解决题目查询 | NOT EXISTS |
| 判题任务领取 | UPDATE WHERE RETURNING |
| 每日刷题统计 | DATE_TRUNC、GROUP BY |

例如统计每个用户成功解决的题目数量并生成排行榜：

```sql
WITH user_stats AS (
    SELECT
        user_id,
        COUNT(DISTINCT problem_id) AS solved_count
    FROM submissions
    WHERE status = 'accepted'
    GROUP BY user_id
)

SELECT
    user_id,
    solved_count,
    DENSE_RANK() OVER (
        ORDER BY solved_count DESC
    ) AS ranking
FROM user_stats;
```

一条 SQL 就能够完成记录过滤、题目去重、用户分组和排行榜计算。

### 第三部分：高频面试题与结构化回答

#### Q1. PostgreSQL 和 MySQL 有什么区别？

PostgreSQL 和 MySQL 都是成熟的关系型数据库，支持 SQL、事务、索引和 MVCC。

两者主要在三个方面存在差异。

第一，功能特性方面，PostgreSQL 支持丰富的数据类型、JSONB、多种索引类型、自定义扩展和较强的复杂查询能力。

第二，底层实现方面，PostgreSQL 主要采用堆表组织数据，通过元组版本实现 MVCC；MySQL 的 InnoDB 使用聚簇索引组织表数据，并通过 Undo Log 和 Read View 实现 MVCC。

第三，应用场景方面，MySQL 广泛应用于互联网业务系统，PostgreSQL 在复杂数据建模、数据分析、半结构化数据和扩展能力方面具有优势。

对于 AI Agent 项目，PostgreSQL 的 JSONB、复杂统计查询和 pgvector 扩展具有较好的适用性。

#### Q2. VARCHAR、CHAR 和 TEXT 有什么区别？

CHAR 是定长字符类型，VARCHAR 是可变长度且可以限制最大长度的字符串类型，TEXT 用于存储可变长度文本。

在 PostgreSQL 中，VARCHAR 和 TEXT 的底层存储及性能基本相同，主要区别在于是否具有长度约束。

固定格式的数据可以考虑 CHAR，用户名等具有明确长度限制的数据适合 VARCHAR，Prompt、模型回答和文档内容适合 TEXT。

#### Q3. DELETE、TRUNCATE 和 DROP 有什么区别？

DELETE 用于删除指定的数据记录，支持 WHERE 条件，并保留表结构。

TRUNCATE 用于快速清空整张表，通常不逐行删除数据，执行效率较高，同时保留表结构。

DROP 用于删除整个数据库对象，包括表结构和表中的数据。

在 PostgreSQL 中，常见的这三类操作都可以在事务中回滚；MySQL 的 TRUNCATE 和 DROP TABLE 通常会隐式提交事务。

#### Q4. WHERE 和 HAVING 有什么区别？

WHERE 用于在分组之前过滤原始记录，HAVING 用于在分组之后过滤聚合结果。

WHERE 可以减少参与后续分组和计算的数据量，而 HAVING 可以根据 COUNT、SUM、AVG 等聚合结果进行筛选。

对于可以在分组之前完成的过滤操作，通常应优先使用 WHERE。

#### Q5. INNER JOIN 和 LEFT JOIN 有什么区别？

INNER JOIN 只返回两张表中满足关联条件的记录。

LEFT JOIN 保留左表中的所有记录，如果右表没有对应数据，则相关字段返回 NULL。

INNER JOIN 适合查询具有明确关联关系的数据，LEFT JOIN 适合需要保留主体记录的查询，例如统计所有 Agent 的运行次数，包括从未运行的 Agent。

#### Q6. ON 和 WHERE 有什么区别？

ON 用于定义表之间的匹配条件，WHERE 用于过滤连接之后的结果。

对于 INNER JOIN，很多条件放在 ON 或 WHERE 中具有相同的效果。

对于 LEFT JOIN，将右表的过滤条件放入 WHERE 可能过滤掉未匹配产生的 NULL 记录，从而改变外连接的语义。

#### Q7. COUNT(*)、COUNT(1) 和 COUNT(column) 有什么区别？

COUNT(*) 和 COUNT(1) 都用于统计结果集中的数据行数量，包括包含 NULL 字段的记录。

COUNT(column) 只统计指定字段中非 NULL 的记录。

COUNT(DISTINCT column) 则在排除 NULL 的基础上统计不同值的数量。

COUNT(*) 和 COUNT(1) 通常会被数据库优化器以相近的方式处理，没有普遍性的性能差异。

#### Q8. IN 和 EXISTS 有什么区别？

IN 用于判断一个值是否属于指定集合，EXISTS 用于判断子查询是否存在至少一条满足条件的记录。

IN 更适合表达集合成员匹配，EXISTS 更适合表达关联记录的存在性判断。

现代数据库优化器可以对两种查询进行优化和转换，实际性能取决于数据规模、索引和执行计划。

当子查询可能包含 NULL 时，NOT EXISTS 通常比 NOT IN 更容易避免空值语义问题。

#### Q9. GROUP BY 与窗口函数有什么区别？

GROUP BY 用于将多条记录聚合为每组一条结果，通常会减少结果集的行数。

窗口函数通过 OVER 定义计算范围，可以在保留原始记录的同时计算排名、分组统计、累计值等指标。

因此 GROUP BY 适合汇总统计，而窗口函数适合需要同时保留明细与统计结果的场景，例如分组 TopK、排行榜和历史指标变化分析。

#### Q10. ROW_NUMBER、RANK 和 DENSE_RANK 有什么区别？

三者都是窗口排名函数。

ROW_NUMBER 为每一行分配唯一的连续序号，即使排序值相同，也会产生不同序号。

RANK 允许并列排名，但并列之后会跳过相应名次。

DENSE_RANK 同样允许并列排名，但后续名次保持连续。

例如对于得分 95、90、90、80，三种排名分别为 1、2、3、4，1、2、2、4，以及 1、2、2、3。

#### Q11. SQL 的逻辑执行顺序是什么？

SQL 的主要逻辑执行顺序是 FROM 和 JOIN、WHERE、GROUP BY、HAVING、窗口计算、SELECT、DISTINCT、ORDER BY，最后是 LIMIT 和 OFFSET。

这一顺序决定了不同子句可以使用的数据和计算结果。

例如 WHERE 在分组之前执行，因此不能直接使用当前查询层的聚合结果；ORDER BY 在 SELECT 之后，可以使用 SELECT 中定义的别名。

实际数据库执行时，查询优化器可以在保证查询语义的前提下调整物理执行计划。

#### Q12. 什么是 UPSERT？如何处理并发插入？

UPSERT 是将 INSERT 和 UPDATE 组合起来的数据操作机制。

当目标记录不存在时执行插入，当插入发生指定的唯一约束冲突时执行更新或忽略。

PostgreSQL 通过 ON CONFLICT 实现，MySQL 通过 ON DUPLICATE KEY UPDATE 实现。

它利用数据库的唯一约束和并发控制机制处理插入竞争，可以避免应用层先查询再插入所产生的并发问题，常用于幂等登记、统计累加和数据同步。

### 第四部分：本阶段重点复习

#### 一、SQL 学习优先级

| 知识点 | 重要程度 | 掌握要求 |
|--------|--------|--------|
| INSERT、SELECT、UPDATE、DELETE | ★★★★★ | 熟练编写 |
| WHERE、ORDER BY、LIMIT | ★★★★★ | 熟练编写 |
| GROUP BY、HAVING | ★★★★★ | 熟练统计 |
| INNER JOIN、LEFT JOIN | ★★★★★ | 熟练关联查询 |
| COUNT 与 NULL | ★★★★★ | 理解语义 |
| 子查询、EXISTS | ★★★★☆ | 熟练使用 |
| CTE | ★★★★☆ | 能拆解复杂查询 |
| 窗口函数 | ★★★★★ | 掌握排名、分组 TopK |
| RETURNING | ★★★★★ | 项目开发重点 |
| ON CONFLICT | ★★★★★ | 并发与幂等重点 |
| PostgreSQL 数据类型 | ★★★★☆ | 能够正确选型 |
| 递归 CTE | ★★☆☆☆ | 了解即可 |
| RIGHT JOIN、FULL JOIN | ★★★☆☆ | 理解用途 |

#### 二、本阶段知识体系

```mermaid
flowchart TD
    n1["PostgreSQL 基础与SQL"]
    n2["数据库基础"]
    n1 --> n2
    n3["Database / Schema / Table"]
    n2 --> n3
    n4["INTEGER / BIGINT / UUID"]
    n2 --> n4
    n5["VARCHAR / TEXT"]
    n2 --> n5
    n6["TIMESTAMPTZ"]
    n2 --> n6
    n7["JSONB"]
    n2 --> n7
    n8["基础查询"]
    n1 --> n8
    n9["CRUD"]
    n8 --> n9
    n10["WHERE"]
    n8 --> n10
    n11["ORDER BY"]
    n8 --> n11
    n12["LIMIT / OFFSET"]
    n8 --> n12
    n13["DISTINCT"]
    n8 --> n13
    n14["聚合查询"]
    n1 --> n14
    n15["COUNT / SUM / AVG"]
    n14 --> n15
    n16["GROUP BY"]
    n14 --> n16
    n17["HAVING"]
    n14 --> n17
    n18["FILTER"]
    n14 --> n18
    n19["多表查询"]
    n1 --> n19
    n20["INNER JOIN"]
    n19 --> n20
    n21["LEFT JOIN"]
    n19 --> n21
    n22["ON 与 WHERE"]
    n19 --> n22
    n23["进阶查询"]
    n1 --> n23
    n24["子查询"]
    n23 --> n24
    n25["IN / EXISTS"]
    n23 --> n25
    n26["CTE"]
    n23 --> n26
    n27["UNION"]
    n23 --> n27
    n28["窗口函数"]
    n23 --> n28
    n29["SQL语义"]
    n1 --> n29
    n30["NULL"]
    n29 --> n30
    n31["COALESCE / NULLIF"]
    n29 --> n31
    n32["CASE WHEN"]
    n29 --> n32
    n33["逻辑执行顺序"]
    n29 --> n33
    n34["PostgreSQL特色"]
    n1 --> n34
    n35["RETURNING"]
    n34 --> n35
    n36["ON CONFLICT"]
    n34 --> n36
    n37["UPSERT"]
    n34 --> n37
    n38["原子条件更新"]
    n34 --> n38
```

至此，第一阶段完成。

**第二阶段：数据库表设计与数据建模。**

接下来重点学习主键、外键、唯一约束、数据库三大范式、一对多与多对多关系、JSONB 查询、软删除、多租户隔离以及任务状态机建模。

这一阶段会更加紧密地结合 AgentHub 的 Agent、Run、ToolCall、Evidence、Approval 和 EvaluationResult 等业务对象，理解为什么数据库表需要这样设计，以及如何让数据库本身承担一部分业务正确性保障。

2026/12/13 19:59:27 · gpt-6-2-thinking

## 2. 表设计与数据建模

### 本章结构图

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

第一阶段学习了如何使用 SQL 操作数据，这一阶段主要解决一个更重要的问题：**数据应该如何组织，数据库表应该如何设计？**

对于 AI Agent 开发岗位，数据库设计能力比记忆大量 SQL 语法更加重要。一个 Agent 平台涉及用户、智能体、会话、工具调用、执行证据、审批记录和评测结果，这些数据之间存在复杂的关联关系。

本阶段重点学习：

- 主键、外键与数据库约束。
- 一对一、一对多、多对多关系。
- 数据库三大范式与反范式设计。
- 自增 ID 与 UUID 的选型。
- PostgreSQL JSONB 数据类型。
- 数据生命周期与软删除。
- 多租户数据隔离。
- 任务状态机与数据库幂等设计。

### 第一部分：核心知识学习

#### 一、数据库约束（Constraint）

数据库约束是数据库用于保证数据合法性和完整性的机制。

假设 AgentHub 中存在用户表，如果完全依靠 Python 业务代码进行校验，就可能出现重复邮箱、空用户名、非法状态等问题。

数据库约束可以从存储层直接阻止非法数据写入。

##### 1. 五种核心约束

| 约束 | 含义 | 典型应用 |
|--------|--------|--------|
| PRIMARY KEY | 主键约束 | 唯一标识用户 |
| FOREIGN KEY | 外键约束 | Agent 必须属于有效用户 |
| UNIQUE | 唯一约束 | 邮箱不能重复 |
| NOT NULL | 非空约束 | 用户名不能为空值 |
| CHECK | 条件检查约束 | Token 数量不能为负数 |
| DEFAULT | 默认值（字段属性） | 创建时间、初始状态 |

一个完整的用户表：

```sql
CREATE TABLE users (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    username VARCHAR(50) NOT NULL,
    token_quota BIGINT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (token_quota >= 0)
);
```

数据库会自动检查这些条件。

```sql
INSERT INTO users (email, username, token_quota)
VALUES ('alice@example.com', 'Alice', -100);
```

由于违反 CHECK 约束，这条 SQL 会执行失败。

##### 2. PRIMARY KEY：主键

主键用于唯一标识表中的每一条记录。

主键具有两个基本特征：

- 唯一性：不能存在重复值。
- 非空性：不能为 NULL。

每张表最多只有一个主键约束，但主键可以由多个字段共同组成，这称为**联合主键（Composite Primary Key）**。

```sql
CREATE TABLE user_roles (
    user_id BIGINT,
    role_id BIGINT,

    PRIMARY KEY (user_id, role_id)
);
```

这里允许一个用户拥有多个角色，也允许一个角色属于多个用户，但同一个用户与角色的组合不能重复。

PostgreSQL 会为主键自动创建唯一 B-tree 索引。

##### 3. UNIQUE：唯一约束

UNIQUE 用于保证某个字段或多个字段的组合不重复。

```sql
email TEXT UNIQUE
```

也可以建立联合唯一约束：

```sql
UNIQUE (tenant_id, agent_name)
```

含义是：同一个租户下不能存在同名 Agent，但不同租户可以创建同名 Agent。

###### PRIMARY KEY 和 UNIQUE 的区别

| 对比维度 | PRIMARY KEY | UNIQUE |
|--------|--------|--------|
| 是否保证唯一 | 是 | 是 |
| 是否允许 NULL | 否 | 默认允许 |
| 每张表的数量 | 最多一个 | 可以有多个 |
| 是否自动创建唯一索引 | 是 | 是 |
| 核心用途 | 标识记录 | 保证业务唯一性 |

PostgreSQL 默认认为不同的 NULL 不互相冲突，因此 UNIQUE 字段可以存在多个 NULL。

如果字段既必须存在又必须唯一，应组合使用：

```sql
email TEXT NOT NULL UNIQUE
```

PostgreSQL 15 及之后的版本还支持 `UNIQUE NULLS NOT DISTINCT`，可以让 NULL 在唯一性检查中被视为相同值。

##### 4. FOREIGN KEY：外键

外键用于保证不同数据表之间的引用关系合法。

```sql
CREATE TABLE agents (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    name TEXT NOT NULL,

    FOREIGN KEY (user_id)
        REFERENCES users(id)
);
```

表之间的关系：

```text
users                         agents

id = 1001  ◀──────────────── user_id = 1001
id = 1002  ◀──────────────── user_id = 1002
```

如果尝试创建一个属于不存在用户的 Agent，数据库会拒绝插入。

外键的核心价值是保证**引用完整性（Referential Integrity）**，避免产生没有关联主体的孤儿数据。

##### 5. 外键的删除策略

如果删除一个用户，那么属于该用户的 Agent 应该如何处理？

数据库提供多种外键删除策略。

| 策略 | 作用 |
|--------|--------|
| NO ACTION | 如果删除后违反外键约束，则拒绝操作 |
| RESTRICT | 阻止删除仍被引用的记录 |
| CASCADE | 级联删除关联记录 |
| SET NULL | 将关联字段设置为 NULL |
| SET DEFAULT | 将关联字段设置为默认值 |

例如：

```sql
FOREIGN KEY (user_id)
    REFERENCES users(id)
    ON DELETE CASCADE
```

删除用户时，会同时删除引用该用户的 Agent。

不同业务应该选择不同策略：

| 业务关系 | 推荐策略 |
|--------|--------|
| Agent 与临时配置 | CASCADE |
| 用户与角色关联表 | CASCADE |
| Agent 与历史执行证据 | RESTRICT 或 NO ACTION |
| 任务与可选负责人 | SET NULL |
| 用户与审计记录 | 保留记录或采用软删除 |

对于 AgentHub 的工具执行证据、审批记录和历史评测结果，通常需要长期保留，因此不适合随意级联删除。

另外，PostgreSQL 会要求外键引用的目标字段具有相应的唯一性，但**不会自动为引用方的外键字段创建索引**。

因此通常需要手动创建：

```sql
CREATE INDEX idx_agents_user_id
ON agents(user_id);
```

这有利于关联查询以及父表记录修改时的引用检查。

##### 6. CHECK 与 NOT NULL

CHECK 用于限制字段的合法取值。

```sql
CHECK (score >= 0 AND score <= 1)
```

也可以限制任务状态：

```sql
CHECK (
    status IN (
        'pending',
        'running',
        'succeeded',
        'failed',
        'cancelled'
    )
)
```

CHECK 表达式结果为 TRUE 或 UNKNOWN 时都可以通过，因此如果字段必须存在，还应该使用 NOT NULL。

```sql
score DOUBLE PRECISION NOT NULL
    CHECK (score >= 0 AND score <= 1)
```

##### 7. 数据库校验与 Pydantic 校验

结合之前学习的 FastAPI：

```text
用户提交请求
      │
      ▼
Pydantic
├── 参数格式校验
├── 数据类型校验
└── 基础取值校验
      │
      ▼
Service 业务层
├── 权限校验
├── 业务规则校验
└── 状态转换校验
      │
      ▼
PostgreSQL
├── 主键约束
├── 唯一约束
├── 外键约束
└── CHECK约束
```

| 层次 | 主要职责 |
|--------|--------|
| Pydantic | 保证输入格式合法 |
| Service | 保证操作符合业务规则 |
| PostgreSQL | 保证最终写入的数据满足完整性约束 |

三层校验相互配合，使系统同时具备良好的错误提示和可靠的数据完整性保障。

#### 二、数据库主键如何设计？

实际项目中最常见的主键方案是自增整数和 UUID。

##### 1. 自增主键

PostgreSQL 推荐使用 Identity Column：

```sql
id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
```

MySQL 对应语法：

```sql
id BIGINT AUTO_INCREMENT PRIMARY KEY
```

PostgreSQL 中也经常见到旧式写法：

```sql
id BIGSERIAL PRIMARY KEY
```

自增整数具有以下优势：

- 占用空间较小。
- 索引通常具有较好的局部性。
- 查询、排序和调试比较方便。

自增 ID 可能因为事务回滚、并发分配等原因出现跳号，因此不能将它当作严格连续的业务编号。

##### 2. UUID 主键

```sql
id UUID PRIMARY KEY DEFAULT gen_random_uuid()
```

也可以由 Python 生成：

```python
import uuid

run_id = uuid.uuid4()
```

UUID 适合需要在多个服务中独立生成标识的场景。

例如：

```text
Agent Run ID
Tool Call ID
Evaluation Run ID
Submission ID
Request ID
```

常见 UUID 类型：

| 类型 | 特点 |
|--------|--------|
| UUIDv4 | 随机生成，使用广泛 |
| UUIDv7 | 包含时间信息，具有更好的时间排序特性 |

UUIDv4 的随机性可能降低 B-tree 索引插入的局部性；UUIDv7 在保留分布式标识能力的同时，可以改善这一问题。

##### 3. 业务主键与代理主键

业务主键（Natural Key）来自真实业务属性，例如邮箱、学号、身份证号码。

代理主键（Surrogate Key）是专门用于标识记录的字段，例如自增 ID、UUID。

例如用户表：

```sql
CREATE TABLE users (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

这里：



id：代理主键，负责稳定标识用户

email：业务唯一键，负责保证邮箱不重复



代理主键通常更加稳定，即使用户更换邮箱，其他表中的关联关系也不需要修改。

##### 4. 主键选型总结

| 方案 | 优点 | 适合场景 |
|--------|--------|--------|
| BIGINT 自增 | 紧凑、查询方便 | 用户表、配置表、普通业务表 |
| UUID | 跨系统独立生成 | Agent Run、评测任务 |
| 联合主键 | 直接表达组合唯一性 | 用户角色、关联表 |
| 业务主键 | 直接对应业务含义 | 稳定且明确的业务标识 |

对于你的项目，可以使用 BIGINT 或 UUID 作为稳定的实体标识，再通过 UNIQUE 约束保证业务层面的唯一性。

#### 三、数据库表之间的三种关系

关系型数据库最重要的能力之一，就是通过表之间的关联表达复杂业务结构。

##### 1. 一对一（One-to-One）

一条记录最多对应另一张表中的一条记录。

例如用户与用户详细资料：



```mermaid
flowchart TD
    n1["users user_profiles"]
    n2["┌ ┐ ┌ ┐"]
    n3["user 001 profile 001"]
    n4["user 002 profile 002"]
    n5["└ ┘ └ ┘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



实现方式是在外键上增加唯一约束：

```sql
CREATE TABLE user_profiles (
    user_id BIGINT PRIMARY KEY REFERENCES users(id),
    avatar_url TEXT,
    biography TEXT
);
```

这里 `user_id` 同时作为主键和外键，因此每个用户最多拥有一份详细资料。

适合将低频访问、敏感信息或者相对独立的扩展字段拆分到另一张表中。

##### 2. 一对多（One-to-Many）

一条记录可以关联多条其他记录。

这是 Agent 系统中最常见的数据关系。

```mermaid
flowchart TD
    n1["User"]
    n2["Agent A"]
    n1 --> n2
    n3["Run 001"]
    n2 --> n3
    n4["Run 002"]
    n2 --> n4
    n5["Run 003"]
    n2 --> n5
    n6["Agent B"]
    n1 --> n6
    n7["Run 004"]
    n6 --> n7
    n8["Run 005"]
    n6 --> n8
```

实现方式是在“多”的一侧保存外键：

```sql
CREATE TABLE agent_runs (
    id UUID PRIMARY KEY,
    agent_id BIGINT NOT NULL REFERENCES agents(id),
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

一个 Agent 可以拥有多个运行记录，而每个运行记录只属于一个 Agent。

##### 3. 多对多（Many-to-Many）

一个 Agent 可以使用多个工具，一个工具也可以被多个 Agent 使用。



```mermaid
flowchart TD
    n1["Agent A Search Tool"]
    n2["Agent B Python Tool"]
    n3["└ SQL Tool"]
    n1 --> n2
    n2 --> n3
```



多对多关系通常通过中间表实现。

```sql
CREATE TABLE tools (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE agent_tools (
    agent_id BIGINT REFERENCES agents(id),
    tool_id BIGINT REFERENCES tools(id),

    PRIMARY KEY (agent_id, tool_id)
);
```

数据关系：

```text
agents          agent_tools          tools

Agent A ──┐     agent_id | tool_id
          ├──── 1        | 101 ───── Search
          └──── 1        | 102 ───── Python

Agent B ─────── 2        | 101 ───── Search
```

中间表不仅可以保存关联关系，还可以保存关系本身的属性：

```sql
CREATE TABLE agent_tools (
    agent_id BIGINT REFERENCES agents(id),
    tool_id BIGINT REFERENCES tools(id),

    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
    timeout_seconds INTEGER NOT NULL DEFAULT 30,

    PRIMARY KEY (agent_id, tool_id)
);
```

这样可以实现不同 Agent 对同一个工具具有不同的执行策略。

##### 4. 三种关系总结

| 关系类型 | 实现方式 | Agent 项目应用 |
|--------|--------|--------|
| 一对一 | 外键 + UNIQUE | 用户与详细配置 |
| 一对多 | 多方保存外键 | Agent 与 Run |
| 多对多 | 中间关联表 | Agent 与 Tool |
| 自关联 | 外键引用当前表 | 任务树、消息回复关系 |

#### 四、数据库三大范式

数据库范式（Normalization）是一套规范化数据组织方式的设计原则，主要目的是减少数据冗余、避免数据异常、提高数据一致性。

理解范式之前，先看一个设计不合理的表。

```text
agent_runs

run_id  agent_name  user_name  user_email   status
────────────────────────────────────────────────────
101     Research    Alice      a@test.com   success
102     Research    Alice      a@test.com   failed
103     Coding      Alice      a@test.com   running
```

同一个用户的姓名和邮箱被重复保存。

如果 Alice 修改邮箱，就需要更新大量运行记录。如果其中一条更新失败，数据就会出现不一致。

这就是数据库冗余带来的**更新异常**。

数据库设计不合理还可能产生插入异常和删除异常。例如必须先有运行记录才能保存 Agent 信息，或者删除最后一条运行记录时意外丢失 Agent 信息。

##### 1. 第一范式（1NF）

第一范式要求字段具有原子性，即每个字段保存符合当前关系模型定义的单一属性值。

例如：

```text
agents

id    name       tool_ids
───────────────────────────
1     Research   "101,102,103"
```

如果将工具 ID 保存为逗号分隔字符串，就很难进行关联查询、外键检查和独立修改。

更合理的设计是：

```text
agents

id    name
──────────────
1     Research

agent_tools

agent_id   tool_id
──────────────────
1          101
1          102
1          103
```

PostgreSQL 的数组和 JSONB 是具有明确语义的复杂数据类型。是否采用这些类型，应根据数据是否需要独立关联、约束和查询来决定。

##### 2. 第二范式（2NF）

在满足第一范式的基础上，所有非主属性都必须完全依赖于候选键，不能只依赖联合候选键的一部分。

例如：

```text
agent_tools

agent_id   tool_id   agent_name   enabled
─────────────────────────────────────────
1          101       Research     true
1          102       Research     false
```

联合主键：

```text
(agent_id, tool_id)
```

其中：



```mermaid
flowchart TD
    n1["enabled 依赖 agent_id + tool_id"]
    n2["agent_name 只依赖 agent_id"]
    n1 --> n2
```



`agent_name` 只依赖联合主键的一部分，因此存在部分依赖。

解决方式是将 Agent 名称保存在 agents 表中。

##### 3. 第三范式（3NF）

在满足第二范式的基础上，进一步消除非主属性对候选键的不必要传递依赖。

例如：

```text
agent_runs

run_id   agent_id   agent_name   status
```

依赖关系：



```mermaid
flowchart TD
    n1["run_id"]
    n2["agent_id"]
    n3["agent_name"]
    n1 --> n2
    n2 --> n3
```



`agent_name` 实际由 `agent_id` 决定。

因此可以拆分为：

```mermaid
flowchart TD
    n1["agents"]
    n2["agent_id"]
    n1 --> n2
    n3["agent_name"]
    n1 --> n3
    n4["agent_runs"]
    n5["run_id"]
    n4 --> n5
    n6["agent_id"]
    n4 --> n6
    n7["status"]
    n4 --> n7
```

需要 Agent 名称时再通过 JOIN 查询。

##### 4. 三大范式的核心区别

| 范式 | 核心要求 | 解决的问题 |
|--------|--------|--------|
| 1NF | 属性值符合原子性要求 | 重复字段、难以独立操作 |
| 2NF | 消除部分依赖 | 联合键导致的数据冗余 |
| 3NF | 消除不必要的传递依赖 | 非主属性之间的冗余依赖 |

可以简单记忆：



第一范式：字段拆合理

第二范式：属性依赖完整的键

第三范式：减少属性之间的传递依赖



实际项目中，能够按照第三范式进行基础表设计，已经足以满足绝大多数 AI 后端开发需求。

#### 五、反范式设计（Denormalization）

反范式设计是指为了提高查询性能、保留历史状态或简化统计，有意识地保存部分冗余数据。

##### 1. 为什么需要反范式？

假设查询一次 Agent 的评测结果，需要关联：

```mermaid
flowchart TD
    n1["evaluation_results"]
    n2["JOIN"]
    n3["evaluation_runs"]
    n4["JOIN"]
    n5["agent_runs"]
    n6["JOIN"]
    n7["agents"]
    n8["JOIN"]
    n9["model_providers"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```

如果每次生成评测报告都需要多次 JOIN，查询成本可能增加。

此时可以在评测结果中保存部分冗余字段。

```sql
CREATE TABLE evaluation_results (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL,

    model_name TEXT,
    model_version TEXT,
    agent_version TEXT,

    score DOUBLE PRECISION
);
```

##### 2. 常见的反范式场景

| 场景 | 冗余数据 | 主要目的 |
|--------|--------|--------|
| 评测报告 | 模型名称、模型版本 | 简化查询、保留历史 |
| Agent 执行记录 | Prompt、配置快照 | 结果复现 |
| 用户统计 | 总运行次数 | 减少重复聚合 |
| 在线判题 | 题目版本 | 保留判题依据 |
| 审计记录 | 执行时的权限与参数 | 保留历史事实 |

对于 AgentHub，**历史快照（Snapshot）尤其重要。**

例如某次评测使用：



Agent 配置版本：V2

模型版本：Model-A

Prompt 版本：V5

知识库版本：V3



一个月后 Agent 配置更新为 V3，如果旧评测报告直接关联当前配置，就无法准确还原当时的实验条件。

因此可以在评测任务中保存配置快照：

```sql
config_snapshot JSONB NOT NULL
```

##### 3. 规范化与反范式如何选择？

| 对比维度 | 规范化 | 反范式 |
|--------|--------|--------|
| 数据冗余 | 较少 | 较多 |
| 更新成本 | 通常较低 | 可能增加 |
| 查询复杂度 | 可能需要 JOIN | 通常较低 |
| 一致性维护 | 相对简单 | 需要额外管理 |
| 适用场景 | 核心业务表 | 查询视图、历史快照、统计 |

实际开发通常先进行规范化设计，再针对高频查询和历史记录进行有目的的反范式优化。

这与 Redis 的缓存设计具有相似思想：都可以通过增加数据副本换取更高的读取效率。

#### 六、PostgreSQL JSONB：半结构化数据存储

JSONB 是 PostgreSQL 对 AI Agent 应用非常有价值的功能，也是它与传统关系型数据库使用方式的重要区别之一。

##### 1. 为什么 Agent 系统需要 JSONB？

不同工具具有不同的参数结构。

搜索工具：

```json
{
    "query": "Redis",
    "top_k": 10
}
```

代码执行工具：

```json
{
    "language": "python",
    "code": "print(1 + 1)",
    "timeout": 30
}
```

邮件工具：

```json
{
    "recipient": "alice@example.com",
    "subject": "Report",
    "body": "Evaluation completed"
}
```

如果为所有工具的每一个参数都创建独立字段，会导致表结构不断变化，并且出现大量空字段。

JSONB 可以将这类动态属性保存在同一个字段中。

```sql
CREATE TABLE tool_calls (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES agent_runs(id),
    tool_name TEXT NOT NULL,
    arguments JSONB NOT NULL,
    result JSONB,
    status TEXT NOT NULL
);
```

##### 2. JSONB 基本查询

插入 JSONB 数据：

```sql
INSERT INTO tool_calls (
    id, run_id, tool_name, arguments, status
)
VALUES (
    gen_random_uuid(),
    :run_id,
    'search',
    '{"query": "Redis", "top_k": 10}'::jsonb,
    'succeeded'
);
```

这里的 `:run_id` 表示由应用程序绑定的运行记录 ID。

读取 JSON 字段：

```sql
SELECT
    arguments -> 'query',
    arguments ->> 'query'
FROM tool_calls;
```

区别：

| 运算符 | 返回类型 | 示例 |
|--------|--------|--------|
| `->` | JSONB | `"Redis"` |
| `->>` | TEXT | `Redis` |
| `#>` | JSONB，按路径访问 | 嵌套对象 |
| `#>>` | TEXT，按路径访问 | 嵌套字段文本 |

例如：

```sql
SELECT *
FROM tool_calls
WHERE arguments ->> 'query' = 'Redis';
```

查询数值字段时，可以进行类型转换：

```sql
SELECT *
FROM tool_calls
WHERE (arguments ->> 'top_k')::INTEGER >= 10;
```

对于可能具有不同数据结构的工具参数，应通过参数 Schema 保证对应字段的类型合法。

##### 3. JSONB 包含查询

PostgreSQL 提供 `@>` 运算符，用于检查 JSONB 是否包含指定结构。

```sql
SELECT *
FROM tool_calls
WHERE arguments @> '{"top_k": 10}'::jsonb;
```

判断某个顶层 Key 是否存在：

```sql
SELECT *
FROM tool_calls
WHERE arguments ? 'query';
```

这些操作可以配合 GIN 索引进行优化：

```sql
CREATE INDEX idx_tool_arguments
ON tool_calls USING GIN (arguments);
```

GIN 索引的工作原理将在第三阶段学习。

##### 4. JSONB 更新

更新 JSONB 中的某个字段：

```sql
UPDATE tool_calls
SET arguments = jsonb_set(
    arguments,
    '{top_k}',
    '20'::jsonb
)
WHERE id = :id;
```

也可以通过 `||` 合并 JSON 对象：

```sql
UPDATE tool_calls
SET arguments = arguments ||
    '{"timeout": 60}'::jsonb
WHERE id = :id;
```

对象中存在相同 Key 时，右侧的值会覆盖左侧的值。

##### 5. 关系型字段与 JSONB 如何分配？

这是 JSONB 学习中最重要的设计问题。

以 Agent 执行记录为例：

```mermaid
flowchart TD
    n1["agent_runs"]
    n2["id                 UUID"]
    n1 --> n2
    n3["tenant_id          BIGINT"]
    n1 --> n3
    n4["agent_id           BIGINT"]
    n1 --> n4
    n5["status             TEXT"]
    n1 --> n5
    n6["token_usage        BIGINT"]
    n1 --> n6
    n7["created_at         TIMESTAMPTZ"]
    n1 --> n7
    n8["model_config       JSONB"]
    n1 --> n8
    n9["config_snapshot    JSONB"]
    n1 --> n9
    n10["runtime_metadata   JSONB"]
    n1 --> n10
```

应该使用独立字段的数据：

| 特征 | 示例 |
|--------|--------|
| 高频查询和过滤 | status、tenant_id |
| 需要关联其他表 | agent_id |
| 需要唯一约束 | idempotency_key |
| 经常用于统计 | token_usage |
| 类型与含义稳定 | created_at |

适合 JSONB 的数据：

| 特征 | 示例 |
|--------|--------|
| 结构不固定 | 工具参数 |
| 不同 Provider 属性不同 | 模型配置 |
| 保存完整历史状态 | 配置快照 |
| 扩展字段频繁变化 | runtime_metadata |
| 外部 API 返回结果 | response_payload |

核心设计原则：

**稳定的业务结构使用关系型字段，动态的扩展结构使用 JSONB。**

##### 6. JSONB 的代价

JSONB 虽然灵活，但也存在一些成本。

- 内部字段的类型约束不如独立列直接。
- 更新大型 JSONB 对象可能增加数据写入成本。
- 复杂路径查询和索引设计更加困难。
- 大量动态字段容易导致数据结构逐渐失控。

因此可以将 Pydantic 的结构校验与 PostgreSQL JSONB 结合起来。

```mermaid
flowchart TD
    n1["Pydantic Model"]
    n2["校验动态参数结构"]
    n3["转换为Python dict"]
    n4["PostgreSQL JSONB"]
    n5["查询 / 索引 / 持久化"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

PostgreSQL 还可以使用 CHECK 检查 JSONB 的基本类型：

```sql
CHECK (jsonb_typeof(arguments) = 'object')
```

##### 7. PostgreSQL JSONB 与 MySQL JSON

| 对比维度 | PostgreSQL JSONB | MySQL JSON |
|--------|--------|--------|
| 存储方式 | 二进制化结构 | 优化的二进制 JSON |
| 路径查询 | 运算符及 JSON 路径函数 | JSON_EXTRACT 等 |
| 包含查询 | `@>` 等运算符 | JSON_CONTAINS |
| 索引机制 | GIN、表达式索引 | 生成列、函数索引、多值索引等 |
| 典型优势 | 灵活查询与索引支持 | 与 MySQL 业务系统集成 |

两者都能支持半结构化数据，PostgreSQL 的 JSONB 配合 GIN 等索引尤其适合复杂配置和动态属性查询。

#### 七、数据生命周期：时间字段、软删除与版本管理

实际业务表除了核心业务字段，还需要记录数据的生命周期。

##### 1. 常用审计字段

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
deleted_at TIMESTAMPTZ
```

| 字段 | 含义 |
|--------|--------|
| created_at | 创建时间 |
| updated_at | 最后修改时间 |
| deleted_at | 删除时间 |
| created_by | 创建者 |
| updated_by | 最后修改者 |
| version | 数据版本号 |

PostgreSQL 中 `DEFAULT NOW()` 只负责提供插入时的默认值，更新记录时不会自动修改 `updated_at`。

通常由业务代码、ORM 或数据库触发器更新。

```sql
UPDATE agents
SET name = 'ResearchAgent V2',
    updated_at = NOW()
WHERE id = 1001;
```

MySQL 则支持常见的自动更新时间写法：

```sql
updated_at TIMESTAMP
DEFAULT CURRENT_TIMESTAMP
ON UPDATE CURRENT_TIMESTAMP
```

##### 2. 物理删除与逻辑删除

物理删除（Hard Delete）直接删除数据库中的记录：

```sql
DELETE FROM agents
WHERE id = 1001;
```

逻辑删除（Soft Delete）通过字段标记数据已经删除：

```sql
UPDATE agents
SET deleted_at = NOW()
WHERE id = 1001;
```

正常查询时过滤已经删除的数据：

```sql
SELECT *
FROM agents
WHERE deleted_at IS NULL;
```

恢复数据：

```sql
UPDATE agents
SET deleted_at = NULL
WHERE id = 1001;
```

| 对比维度 | 物理删除 | 逻辑删除 |
|--------|--------|--------|
| 数据记录 | 删除 | 保留 |
| 恢复能力 | 依赖备份等机制 | 可以恢复 |
| 查询复杂度 | 较低 | 需要过滤 |
| 存储占用 | 后续可回收或复用 | 持续占用 |
| 适用场景 | 临时数据、正式数据清理 | 用户资源、Agent、知识库 |

##### 3. 软删除与唯一约束的冲突

假设 Agent 名称在同一个租户内必须唯一：

```sql
UNIQUE (tenant_id, name)
```

用户创建了一个名为 ResearchAgent 的智能体，后来将其逻辑删除。

如果再次创建同名 Agent，数据库仍然会报告唯一约束冲突，因为原来的记录依然存在。

PostgreSQL 可以通过**部分唯一索引（Partial Unique Index）**解决：

```sql
CREATE UNIQUE INDEX uq_active_agent_name
ON agents (tenant_id, name)
WHERE deleted_at IS NULL;
```

这样只有未删除的 Agent 才参与名称唯一性检查。

这是 PostgreSQL 在实际业务建模中非常实用的一个功能。

##### 4. 数据版本号

版本号通常用于记录数据修改次数和进行并发控制。

```sql
version INTEGER NOT NULL DEFAULT 1
```

更新记录：

```sql
UPDATE agents
SET name = 'New Agent',
    version = version + 1
WHERE id = 1001
  AND version = 3
RETURNING version;
```

如果两个请求同时读取了 version=3：



```mermaid
flowchart TD
    n1["请求 A：根据 version=3 更新"]
    n2["成功，版本变为4"]
    n3["请求 B：根据 version=3 更新"]
    n4["条件不满足，更新失败"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



这样可以防止后提交的请求直接覆盖其他请求已经完成的修改。

这种方式就是基于版本号实现的**乐观锁**，第四阶段会结合 MVCC 和事务深入讲解。

#### 八、多租户数据库设计（Multi-tenancy）

AgentHub 作为一个智能体平台，需要支持多个用户或组织共同使用系统。

租户（Tenant）通常表示一个具有独立数据范围、权限体系和资源配额的组织或账户空间。

```mermaid
flowchart TD
    n1["AgentHub 平台"]
    n2["Tenant A"]
    n1 --> n2
    n3["用户"]
    n2 --> n3
    n4["Agent"]
    n2 --> n4
    n5["知识库"]
    n2 --> n5
    n6["评测结果"]
    n2 --> n6
    n7["Tenant B"]
    n1 --> n7
    n8["用户"]
    n7 --> n8
    n9["Agent"]
    n7 --> n9
    n10["知识库"]
    n7 --> n10
    n11["评测结果"]
    n7 --> n11
```

##### 1. 三种多租户架构

| 架构 | 实现方式 | 隔离程度 | 管理成本 |
|--------|--------|--------|--------|
| Shared Table | 共享表，通过 tenant_id 隔离 | 相对较低 | 低 |
| Shared Database | 共享数据库，不同 Schema | 中等 | 中 |
| Database Per Tenant | 每个租户独立数据库 | 较高 | 高 |

对于中小型 SaaS 和个人 Agent 项目，通常优先采用共享表模式。

##### 2. tenant_id 数据隔离

```sql
CREATE TABLE knowledge_bases (
    id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    name TEXT NOT NULL,

    UNIQUE (tenant_id, name)
);
```

查询时：

```sql
SELECT *
FROM knowledge_bases
WHERE tenant_id = :tenant_id;
```

其中 `tenant_id` 应从服务端认证后的用户身份与租户关系中确定。

对应索引：

```sql
CREATE INDEX idx_kb_tenant
ON knowledge_bases(tenant_id);
```

##### 3. 防止跨租户错误关联

假设一个 Agent 属于租户 A，但运行记录中的 `tenant_id` 却被错误设置成了租户 B。

普通外键如果只检查 Agent ID，就无法发现这种不一致。

可以通过联合外键解决：

```sql
CREATE TABLE agents (
    id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    name TEXT NOT NULL,

    UNIQUE (tenant_id, id)
);
```

```sql
CREATE TABLE agent_runs (
    id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    agent_id UUID NOT NULL,

    FOREIGN KEY (tenant_id, agent_id)
        REFERENCES agents(tenant_id, id)
);
```

此时数据库会同时检查 `tenant_id` 和 `agent_id` 是否匹配。



```text
tenant_id = A
agent_id  = 001
tenant_id = B
agent_id  = 001
```

```mermaid
flowchart TD
    n1["Agent："]
    n2["Run："]
    n3["联合外键检查 拒绝写入"]
    n1 --> n2
    n2 --> n3
```



这种设计不仅保证表之间存在关联，还保证关联对象属于同一个租户。

##### 4. PostgreSQL RLS：行级安全

RLS（Row-Level Security）允许 PostgreSQL 在数据库层控制用户可以访问哪些数据行。



**普通查询权限**：用户能否访问这张表？

**RLS**：用户能否访问这张表中的某一行？



在前面的共享表架构中，如果开发者遗漏了 tenant_id 查询条件，可能导致跨租户数据泄露。

RLS 可以在数据库层增加一层行级访问策略，配合服务端身份绑定限制查询和写入范围。

它属于 PostgreSQL 的重要特色功能，后续在项目综合设计阶段再学习具体实现。

#### 九、数据库状态机设计

这部分与你的 AgentHub 和 Interview-Forge 都非常相关。

Agent 执行、批量评测、在线判题、文档入库都属于具有生命周期的任务。

##### 1. 什么是状态机？

状态机（State Machine）通过有限的状态集合和明确的转换规则描述一个业务对象的生命周期。

例如 Agent 运行任务：



```mermaid
flowchart TD
    n1["PENDING"]
    n2["RUNNING"]
    n3["/ \"]
    n4["SUCCEEDED FAILED CANCELLED"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



如果支持重试：



```mermaid
flowchart TD
    n1["FAILED"]
    n2["RETRYING"]
    n3["RUNNING"]
    n1 --> n2
    n2 --> n3
```



状态机的主要价值是将业务执行过程中的合法操作显式定义出来。

##### 2. 状态字段如何存储？

常见方案包括：

| 方案 | 示例 | 特点 |
|--------|--------|--------|
| INTEGER | 0、1、2、3 | 紧凑，但可读性较差 |
| TEXT + CHECK | pending、running | 清晰、灵活 |
| PostgreSQL ENUM | 自定义枚举类型 | 类型约束明确 |
| 独立状态表 | status_id | 适合可配置状态及其属性 |

PostgreSQL ENUM 示例：

```sql
CREATE TYPE task_status AS ENUM (
    'pending',
    'running',
    'succeeded',
    'failed',
    'cancelled'
);
```

使用：

```sql
status task_status NOT NULL DEFAULT 'pending'
```

对于持续迭代的 Agent 项目，可以优先选择 TEXT + CHECK 或应用层枚举配合数据库约束，便于理解和迁移。

##### 3. 状态值合法与状态转换合法

这两个概念需要区分。



状态值合法：

pending   ✓ running   ✓ unknown_x ×





```mermaid
flowchart TD
    n1["状态转换合法："]
    n2["pending running ✓"]
    n3["running succeeded ✓"]
    n4["succeeded pending ×"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



CHECK 约束可以检查状态值是否合法，但无法直接通过普通行级 CHECK 判断旧状态到新状态的转换是否合法。

状态转换可以通过业务层状态机、原子条件更新或者数据库触发器实现。

##### 4. 原子状态转换

Worker 领取任务：

```sql
UPDATE agent_runs
SET status = 'running',
    worker_id = :worker_id
WHERE id = :run_id
  AND status = 'pending'
RETURNING id;
```

完成任务：

```sql
UPDATE agent_runs
SET status = 'succeeded',
    finished_at = NOW()
WHERE id = :run_id
  AND status = 'running'
  AND worker_id = :worker_id
RETURNING id;
```

这样可以限制业务状态只能从满足条件的旧状态转换到新状态。

对于可重新领取的长时间任务，还可以增加：

```text
worker_id

lease_until

lease_fence

attempt_count
```

通过执行租约和 Fencing Token，防止旧 Worker 恢复后覆盖新 Worker 的结果。

这正好可以串联之前学习的 Redis 分布式锁与 AgentHub 中的执行所有权控制。

##### 5. 状态历史记录

有些系统不仅需要知道当前状态，还需要知道状态是如何变化的。

```sql
CREATE TABLE task_status_history (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    task_id UUID NOT NULL,
    old_status TEXT,
    new_status TEXT NOT NULL,
    reason TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

例如：



task_id   old_status  new_status   reason ────────────────────────────────────────────── 001       pending     running      worker领取 001       running     failed       模型超时 001       failed      retrying     自动重试 001       retrying    running      重新执行 001       running     succeeded    核验通过



当前状态用于快速查询，状态历史用于审计、故障分析和任务恢复。

实际更新时，可以在同一个数据库事务中修改任务状态并插入状态历史。

#### 十、数据库唯一约束与幂等设计

Redis 阶段学习过 `SET NX` 可以用于防重复请求，而关系型数据库通常通过唯一约束实现持久化的业务唯一性。

##### 1. 为什么不能先查询再插入？

```python
if not db.exists(request_id):
    db.insert_task(request_id)
```

多个请求同时执行时：



```mermaid
flowchart TD
    n1["请求 A 查询 不存在"]
    n2["请求 B 查询 不存在"]
    n3["请求 A 插入 成功"]
    n4["请求 B 插入 也成功"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



检查和插入是两个独立操作，可能产生并发竞争。

##### 2. 使用 UNIQUE 约束

```sql
CREATE TABLE task_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id BIGINT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',

    UNIQUE (tenant_id, idempotency_key)
);
```

创建任务：

```sql
INSERT INTO task_requests (
    tenant_id,
    idempotency_key,
    request_hash
)
VALUES (
    :tenant_id,
    :idempotency_key,
    :request_hash
)
ON CONFLICT (tenant_id, idempotency_key)
DO NOTHING
RETURNING id;
```

这样无论有多少个并发请求，数据库都只允许存在一条具有相同业务幂等标识的记录。

之后可以根据已保存的请求参数哈希、执行状态和结果处理重复请求。

##### 3. Redis 与 PostgreSQL 幂等控制对比

| 对比维度 | Redis SET NX | PostgreSQL UNIQUE |
|--------|--------|--------|
| 核心能力 | 原子登记 | 持久化唯一性约束 |
| 生命周期 | 常使用 TTL | 随业务数据保存 |
| 数据可靠性 | 取决于 Redis 部署 | 数据库事务和持久化机制 |
| 适合场景 | 临时去重、并发协调 | 业务记录、任务创建 |
| 状态与结果 | 需要额外存储 | 可以与业务记录统一管理 |

对于重要的 Agent 工具调用、评测任务和判题提交，数据库唯一约束通常是非常有效的业务完整性保障。

### 第二部分：结合自己的 AI Agent 项目

#### 十一、AgentHub 的整体数据库建模

现在将前面的主键、外键、表关系、JSONB、范式、状态机和幂等性串联起来。

##### 1. 核心业务实体关系

```text
Tenant 租户
│
├── User 用户
│
├── Agent 智能体
│   │
│   ├── AgentVersion 配置版本
│   │
│   ├── AgentTool 工具关联 ──── Tool 工具
│   │
│   └── AgentRun 运行记录
│       │
│       ├── ToolCall 工具调用
│       │   ├── Evidence 执行证据
│       │   └── Approval 审批记录
│       │
│       └── RunEvent 执行事件
│
├── KnowledgeBase 知识库
│   └── Document 文档
│       └── Chunk 文档切片
│
└── EvaluationRun 评测任务
    ├── Dataset 测试数据集
    └── EvaluationResult 评测结果
        └── MetricScore 指标得分
```

这是根据 AgentHub 的业务功能抽象出的参考数据模型。

##### 2. 各类业务表的设计重点

| 数据表 | 核心设计 |
|--------|--------|
| agents | 主键、租户隔离、软删除 |
| agent_versions | 版本号、配置快照 |
| agent_tools | 多对多关联、执行策略 |
| agent_runs | 状态机、执行租约 |
| tool_calls | 幂等键、JSONB 参数、调用身份 |
| evidence | 执行证据、核验状态、来源记录 |
| approvals | 审批人、审批结果、审批时间 |
| evaluation_runs | 评测配置快照、任务状态 |
| evaluation_results | 用例级唯一约束 |
| metric_scores | 指标名称、分数、评分版本 |

##### 3. Agent 运行记录表

下面是一张综合性的业务表设计。

```sql
CREATE TABLE agent_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    tenant_id BIGINT NOT NULL,
    agent_id UUID NOT NULL,

    -- 任务状态
    status TEXT NOT NULL DEFAULT 'pending',

    -- 执行控制
    worker_id TEXT,
    lease_until TIMESTAMPTZ,
    lease_fence BIGINT NOT NULL DEFAULT 0,
    attempt_count INTEGER NOT NULL DEFAULT 0,

    -- 执行统计
    token_usage BIGINT NOT NULL DEFAULT 0,

    -- 幂等管理
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,

    -- 配置快照
    config_snapshot JSONB NOT NULL,

    -- 生命周期
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,

    UNIQUE (tenant_id, idempotency_key),

    FOREIGN KEY (tenant_id, agent_id)
        REFERENCES agents(tenant_id, id),

    CHECK (token_usage >= 0),
    CHECK (attempt_count >= 0),

    CHECK (
        status IN (
            'pending',
            'running',
            'succeeded',
            'failed',
            'cancelled'
        )
    )
);
```

这张表包含了本阶段几乎所有重要知识。

| 设计 | 解决的问题 |
|--------|--------|
| UUID | 稳定的运行任务标识 |
| 联合外键 | 防止跨租户错误关联 |
| UNIQUE | 防止重复创建任务 |
| CHECK | 限制非法状态与数值 |
| JSONB | 保存动态配置快照 |
| lease_fence | 管理执行所有权 |
| 时间字段 | 记录任务生命周期 |

##### 4. 评测结果应该如何存储？

结合 AgentHub 已有的评测维度，可以将固定指标与动态指标分开设计。

```mermaid
flowchart TD
    n1["evaluation_results"]
    n2["id"]
    n1 --> n2
    n3["evaluation_run_id"]
    n1 --> n3
    n4["test_case_id"]
    n1 --> n4
    n5["attempt_no"]
    n1 --> n5
    n6["success"]
    n1 --> n6
    n7["score"]
    n1 --> n7
    n8["latency_ms"]
    n1 --> n8
    n9["token_usage"]
    n1 --> n9
    n10["scorer_version"]
    n1 --> n10
    n11["details JSONB"]
    n1 --> n11
```

其中：

```sql
UNIQUE (
    evaluation_run_id,
    test_case_id,
    attempt_no
)
```

可以保证同一个评测任务下，同一个测试用例的同一次执行结果不会重复写入，同时允许保留不同重试轮次的历史记录。

如果评测指标需要灵活扩展，可以建立独立的指标表：

```sql
CREATE TABLE metric_scores (
    result_id UUID NOT NULL
        REFERENCES evaluation_results(id),

    metric_name TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    score DOUBLE PRECISION,

    details JSONB,

    PRIMARY KEY (
        result_id,
        metric_name,
        metric_version
    )
);
```

这样可以方便地增加：

```text
Task Success Rate
Tool Correctness
Argument Accuracy
Evidence Verification
Execution Efficiency
Approval Compliance
```

每增加一个指标，不需要修改数据库表结构。

对于你之前 AgentHub 的评测体系重构、评分器 Registry、证据等级和多场景评分设计，这种关系型记录与动态指标相结合的方式具有较好的适用性。

#### 十二、Interview-Forge 在线判题系统

在线判题系统可以抽象为以下数据模型。

```mermaid
flowchart TD
    n1["User"]
    n2["Submission 提交记录"]
    n1 --> n2
    n3["Problem 题目"]
    n2 --> n3
    n4["ProblemVersion 题目版本"]
    n3 --> n4
    n5["TestCase 测试用例"]
    n4 --> n5
    n6["JudgeResult 判题结果"]
    n2 --> n6
    n7["CaseResult 用例执行结果"]
    n6 --> n7
```

##### 设计重点

| 功能 | 数据库设计 |
|--------|--------|
| 用户提交代码 | 一对多关系 |
| 题目与测试用例 | 一对多关系 |
| 编程语言配置 | 独立配置或 JSONB |
| 判题任务状态 | 状态机 |
| 防止重复提交请求 | UNIQUE + 幂等键 |
| 判题资源消耗 | 独立数值字段 |
| 错误输出和执行详情 | TEXT / JSONB |
| 历史判题复现 | 题目版本、测试用例版本 |
| 排行榜统计 | 聚合查询、统计表 |

这里尤其需要考虑题目更新之后，如何保证历史判题结果仍然能够解释和复现。

例如在判题记录中保存：

```text
problem_version_id

test_case_version

judge_runtime_version

time_limit_ms

memory_limit_kb
```

这与 AgentHub 评测任务保存模型版本、Prompt 版本和知识库版本属于同一种设计思想：**业务结果需要绑定产生该结果时的执行条件。**

#### 十三、数据库表设计的通用流程

以后开发一个新的后端项目，可以按照下面的顺序进行数据库设计。

```mermaid
flowchart TD
    n1["分析业务需求"]
    n2["识别核心业务实体"]
    n3["确定实体之间的关系"]
    n4["设计主键与字段类型"]
    n5["添加数据库完整性约束"]
    n6["设计状态机与数据生命周期"]
    n7["根据查询需求设计索引"]
    n8["根据性能需求适当反范式化"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```

例如设计 Agent 评测系统：

| 步骤 | 设计结果 |
|--------|--------|
| 识别实体 | Dataset、Run、Case、Result |
| 确定关系 | Run 与 Result 一对多 |
| 主键选择 | UUID |
| 数据类型 | TEXT、DOUBLE PRECISION、JSONB |
| 唯一性约束 | Run + Case + Attempt |
| 状态管理 | Pending、Running、Succeeded |
| 历史保存 | 配置快照、评分版本 |
| 查询优化 | Run ID、状态、创建时间索引 |

这套流程比单纯记住数据库三大范式更加重要，因为它可以直接用于项目开发。

### 第三部分：高频面试题与结构化回答

#### Q1. 数据库有哪些常见约束？分别有什么作用？

数据库常见约束主要包括主键约束、外键约束、唯一约束、非空约束和 CHECK 约束。

主键用于唯一标识记录，外键用于保证表之间的引用完整性，唯一约束用于保证业务字段或字段组合不重复，非空约束用于保证必要字段存在，CHECK 约束用于限制字段的合法取值。

这些约束可以在数据库层保证数据完整性，与应用层参数校验和业务规则校验形成多层保障。

#### Q2. 主键、唯一键和外键有什么区别？

三者分别解决记录标识、业务唯一性和数据关联的问题。

主键用于唯一标识一条记录，具有唯一且非空的特点。

唯一键用于保证某个字段或多个字段的组合不重复，一张表可以存在多个唯一约束。

外键用于建立不同表之间的引用关系，并保证关联记录合法。

在业务系统中，通常使用代理主键标识记录，使用唯一约束保证业务唯一性，使用外键维护数据完整性。

#### Q3. 自增 ID 和 UUID 有什么区别？如何选择？

自增 ID 通常使用整数类型，具有存储空间小、索引局部性较好和调试方便的特点，适合普通业务实体。

UUID 可以由不同服务独立生成，适合分布式任务、跨系统标识和外部接口中的资源 ID。

随机 UUID 可能增加索引空间并降低插入局部性，而具有时间排序特性的 UUID 可以改善这一问题。

实际选型需要综合考虑数据规模、分布式生成需求、索引成本以及系统间标识传递方式。

#### Q4. 数据库的一对一、一对多、多对多关系如何实现？

一对一关系通常通过外键结合唯一约束实现，保证一个关联对象最多对应一条记录。

一对多关系通过在多方保存外键实现，例如一个 Agent 对应多个运行记录。

多对多关系通过中间关联表实现，中间表分别保存两侧实体的外键，并通过联合主键或唯一约束防止重复关联。

中间表还可以保存关系本身的业务属性，例如 Agent 使用工具时的权限和审批策略。

#### Q5. 数据库三大范式是什么？

第一范式要求属性值符合原子性要求，避免将需要独立操作的多个属性混合存储。

第二范式要求非主属性完全依赖于候选键，消除对联合候选键的部分依赖。

第三范式进一步减少非主属性对候选键的不必要传递依赖。

数据库范式的主要目的是减少数据冗余，避免插入异常、更新异常和删除异常，提高数据完整性与可维护性。

#### Q6. 什么是反范式设计？为什么需要反范式？

反范式设计是指在规范化数据库结构的基础上，为特定业务需求有意识地增加部分冗余数据。

其主要作用包括减少多表 JOIN、降低重复聚合开销，以及保存历史业务状态。

例如在 Agent 评测任务中保存模型配置、Prompt 和知识库版本快照，可以保证历史结果具有可追溯性。

反范式的代价是增加存储和一致性管理成本，因此通常用于明确的高频查询、统计或者历史审计场景。

#### Q7. PostgreSQL 的 JSON 和 JSONB 有什么区别？

JSON 保存原始 JSON 文本，可以保留空白、键顺序和重复键等信息。

JSONB 则将 JSON 解析为二进制化结构，写入时需要进行解析转换，但通常具有更好的查询效率，并支持 GIN 等索引机制。

对于需要频繁查询和筛选的动态配置、工具参数及运行元数据，通常优先选择 JSONB。

对于需要保留原始文本格式的场景，可以选择 JSON 或 TEXT。

#### Q8. 为什么使用 PostgreSQL JSONB，而不是将所有数据都设计成关系型字段？

关系型字段适合结构稳定、需要关联查询、约束和高频统计的业务数据。

JSONB 适合结构动态变化、不同业务对象具有不同属性的数据，例如 Agent 工具调用参数、模型配置和外部 API 返回结果。

通过关系型字段与 JSONB 相结合，可以同时获得结构化数据的完整性和半结构化数据的灵活性。

实际设计中，我会将用户 ID、任务状态、时间、评分等核心字段独立建模，将动态配置和扩展信息保存在 JSONB 中。

#### Q9. 软删除和物理删除有什么区别？软删除有哪些问题？

物理删除直接删除数据库记录，适合不需要保留历史的数据。

软删除通过 deleted_at 或 is_deleted 字段标记数据已经删除，可以支持历史查询、数据恢复和审计。

软删除主要存在三个问题：查询需要额外过滤、数据会持续占用存储空间，以及可能与唯一约束发生冲突。

PostgreSQL 可以通过部分唯一索引，只对未删除的记录进行唯一性检查，从而解决软删除后的业务名称复用问题。

#### Q10. 如何设计多租户数据库？

常见多租户架构包括共享表、共享数据库中的独立 Schema，以及每个租户独立数据库。

共享表模式通常通过 tenant_id 实现数据隔离，部署和维护成本较低，适合中小型业务平台。

在数据完整性方面，可以通过租户级联合唯一约束和联合外键防止跨租户错误关联。

在访问控制方面，可以结合服务端权限校验和 PostgreSQL RLS 限制数据访问范围。

#### Q11. 如何使用数据库保证接口幂等性？

可以通过业务唯一标识、唯一约束和执行状态管理实现。

首先，为同一个逻辑业务请求生成稳定的幂等键，并绑定租户身份和请求参数。

其次，通过数据库联合唯一约束保证相同业务标识只能创建一条记录，并使用 PostgreSQL 的 ON CONFLICT 处理并发插入。

最后，持久化任务执行状态和结果，重复请求根据已有记录返回结果或进行安全重试。

这种方式可以将幂等控制与核心业务数据统一管理。

#### Q12. 如何设计可靠的任务状态机？

任务状态机需要明确状态集合、合法状态转换和执行所有权三个方面。

首先，定义 Pending、Running、Succeeded、Failed 等有限状态，并通过数据库约束保证状态值合法。

其次，通过业务规则和带旧状态条件的原子 UPDATE 保证状态转换符合业务要求。

最后，对于分布式 Worker，可以结合执行租约、Fencing Token 和版本号管理任务执行资格，避免旧执行者覆盖新结果。

同时可以保存状态变化历史，支持故障分析、任务恢复和审计。

#### Q13. 为什么 Agent 评测系统需要保存配置快照？

因为 Agent 的模型、Prompt、知识库和工具配置都可能随着系统迭代发生变化。

如果评测结果只关联当前配置，就无法准确还原历史评测时的执行条件，影响结果的可解释性与可复现性。

因此可以在评测任务创建时保存模型版本、Agent 配置、数据集版本和评分器版本，并通过 JSONB 保存动态配置快照。

这样能够将评测结果与实际执行条件绑定，为实验比较、版本回归测试和执行审计提供依据。

### 第四部分：本阶段重点总结

#### 一、知识掌握优先级

| 知识点 | 重要程度 | 掌握要求 |
|--------|--------|--------|
| PRIMARY KEY / UNIQUE | ★★★★★ | 熟练使用 |
| FOREIGN KEY | ★★★★★ | 理解引用完整性 |
| 一对多与多对多关系 | ★★★★★ | 能够独立建模 |
| 数据库三大范式 | ★★★★★ | 能够面试回答 |
| 自增 ID 与 UUID | ★★★★☆ | 理解选型 |
| JSONB | ★★★★★ | 熟练查询与设计 |
| 反范式与配置快照 | ★★★★★ | 结合 Agent 项目理解 |
| 软删除 | ★★★★☆ | 掌握典型实现 |
| 多租户设计 | ★★★★☆ | 理解隔离机制 |
| 状态机与条件更新 | ★★★★★ | 熟练应用 |
| 数据库幂等性 | ★★★★★ | 理解并发保障 |
| ENUM、RLS | ★★★☆☆ | 了解基本作用 |

#### 二、本阶段知识体系

```mermaid
flowchart TD
    n1["数据库表设计与数据建模"]
    n2["数据完整性"]
    n1 --> n2
    n3["PRIMARY KEY"]
    n2 --> n3
    n4["FOREIGN KEY"]
    n2 --> n4
    n5["UNIQUE"]
    n2 --> n5
    n6["NOT NULL"]
    n2 --> n6
    n7["CHECK"]
    n2 --> n7
    n8["主键设计"]
    n1 --> n8
    n9["BIGINT"]
    n8 --> n9
    n10["UUID"]
    n8 --> n10
    n11["联合主键"]
    n8 --> n11
    n12["业务主键与代理主键"]
    n8 --> n12
    n13["数据关系"]
    n1 --> n13
    n14["一对一"]
    n13 --> n14
    n15["一对多"]
    n13 --> n15
    n16["多对多"]
    n13 --> n16
    n17["数据组织"]
    n1 --> n17
    n18["三大范式"]
    n17 --> n18
    n19["反范式设计"]
    n17 --> n19
    n20["历史配置快照"]
    n17 --> n20
    n21["PostgreSQL特色"]
    n1 --> n21
    n22["JSONB"]
    n21 --> n22
    n23["部分唯一索引"]
    n21 --> n23
    n24["ENUM"]
    n21 --> n24
    n25["RLS"]
    n21 --> n25
    n26["业务正确性"]
    n1 --> n26
    n27["软删除"]
    n26 --> n27
    n28["多租户隔离"]
    n26 --> n28
    n29["任务状态机"]
    n26 --> n29
    n30["唯一约束与幂等"]
    n26 --> n30
    n31["版本号与执行所有权"]
    n26 --> n31
```

至此，第二阶段完成。

**第三阶段：索引与 SQL 查询优化。**

这是整个数据库课程中面试价值最高的章节之一。我们将重点学习 B 树与 B+ 树、PostgreSQL 与 MySQL 的数据组织区别、聚簇索引、回表、覆盖索引、联合索引、最左前缀原则、GIN 索引、索引失效、EXPLAIN ANALYZE、JOIN 执行算法和深分页优化。

这一阶段需要比前两个阶段稍微深入一些，重点搞清楚数据库为什么快、为什么慢，以及如何通过索引和执行计划进行针对性优化。

2026/12/13 20:03:03 · gpt-6-2-thinking

> **已搜索 2 个网站**
>
>
>
> 思考了 3m 53s

## 3. 索引与查询优化

### 本章结构图

```mermaid
flowchart TD
    Root["根节点 只存索引键"] --> L1["叶子页 有序 存键与 TID"]
    Root --> L2["叶子页 有序 存键与 TID"]
    L1 --> P["按 TID 访问堆表元组"]
    L2 --> P
    L1 --> N["叶子间双向链表 支撑范围扫描"]
    L2 --> N
```

```mermaid
flowchart TD
    A["联合索引 tenant_id, status, created_at"] --> B["先按 tenant_id 排序"]
    B --> C["tenant_id 相同再按 status 排序"]
    C --> D["前两者相同再按 created_at 排序"]
    D --> EFG["tenant_id 等值：用前缀<br/>tenant_id + status 等值：用前两列<br/>仅 status：无法定位连续区间"]
```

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

这是整个数据库课程中最重要的阶段之一，也是互联网后端面试的核心考点。

前两个阶段学习了如何查询数据、如何设计数据表，这一阶段主要解决三个问题：

- 数据库为什么能够快速查询大量数据？
- 如何针对具体 SQL 设计合适的索引？
- 当数据库查询变慢时，如何定位问题并优化？

本阶段以 PostgreSQL 为主，同时重点补充 MySQL InnoDB 的 B+ 树、聚簇索引、回表、覆盖索引和最左前缀原则。这些知识在互联网面试中出现的频率很高。

### 第一部分：核心知识学习

#### 一、索引的本质

索引（Index）是一种辅助数据库快速定位数据的数据结构，本质上是通过额外的存储空间和维护成本，减少查询时需要访问的数据量。

假设 AgentHub 的运行记录表中有 100 万条数据。

```sql
SELECT *
FROM agent_runs
WHERE id = 952700;
```

没有索引时，数据库可能需要扫描整张表。

```mermaid
flowchart TD
    n1["数据表"]
    n2["第1条记录       ×"]
    n1 --> n2
    n3["第2条记录       ×"]
    n1 --> n3
    n4["第3条记录       ×"]
    n1 --> n4
    n5["..."]
    n1 --> n5
    n6["第952700条记录  ✓"]
    n1 --> n6
    n7["..."]
    n1 --> n7
```

这种方式称为全表扫描（Sequential Scan / Full Table Scan）。

建立索引后：



```mermaid
flowchart TD
    n1["查询条件 id = 952700"]
    n2["索引结构"]
    n3["快速定位"]
    n4["目标记录"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



创建索引的语法：

```sql
CREATE INDEX idx_runs_agent_id
ON agent_runs(agent_id);
```

删除索引：

```sql
DROP INDEX idx_runs_agent_id;
```

##### 索引的收益与代价

| 优点 | 代价 |
|--------|--------|
| 加快条件查询 | 占用额外存储空间 |
| 加快多表关联 | 插入数据时需要维护索引 |
| 优化排序和范围查询 | 删除、修改数据存在维护开销 |
| 支持唯一性约束 | 索引过多会增加写入压力 |

因此，索引设计的核心是：**根据高频查询方式建立索引，而不是为每个字段都建立索引。**

#### 二、为什么数据库索引通常采用 B+ 树？

要理解数据库索引为什么采用 B+ 树，需要先理解数据库与普通内存数据结构的区别。

数据库中的大量数据保存在磁盘中，访问磁盘数据通常以页（Page）为单位。

PostgreSQL 的默认数据页大小为 8KB，MySQL InnoDB 的默认页大小为 16KB。

```mermaid
flowchart TD
    n1["磁盘文件"]
    n2["Page 1"]
    n1 --> n2
    n3["Record A"]
    n2 --> n3
    n4["Record B"]
    n2 --> n4
    n5["Record C"]
    n2 --> n5
    n6["Page 2"]
    n1 --> n6
    n7["Record D"]
    n6 --> n7
    n8["Record E"]
    n6 --> n8
    n9["Page 3"]
    n1 --> n9
```

数据库索引设计不仅要考虑算法时间复杂度，还需要尽可能减少访问的数据页数量。

##### 1. 哈希表



```mermaid
flowchart TD
    n1["Key"]
    n2["Hash函数"]
    n3["目标位置"]
    n1 --> n2
    n2 --> n3
```



哈希表的平均查找复杂度为 O(1)，非常适合等值查询。

```sql
WHERE id = 1001
```

但是哈希表缺乏自然的顺序结构，不适合范围查询、排序和顺序遍历。

```sql
WHERE id BETWEEN 1000 AND 2000

ORDER BY created_at DESC
```

因此哈希索引虽然有价值，但无法满足关系型数据库的大部分查询需求。

##### 2. 二叉搜索树与红黑树

红黑树是一种平衡二叉搜索树，查找、插入和删除的时间复杂度都是 O(log N)。

```text
           50
         /    \
       25      75
      /  \    /  \
    10   30  60   90
```

但二叉树的每个节点最多只有两个子节点。当数据量非常大时，树的高度也会增加。

假设存在 100 万条数据，理想平衡二叉树的高度约为 20 层。

如果树节点分散在不同磁盘页中，就可能产生较多的页面访问。

##### 3. B 树（B-Tree）

B 树是一种多路平衡搜索树，每个节点可以保存多个关键字，并拥有多个子节点。

```text
               [30 | 60]
             /     |      \
            /      |       \
     [10 | 20] [40 | 50] [70 | 80 | 90]
```

与二叉树相比，B 树拥有更高的分支数量，可以显著降低树的高度。

数据库可以让一个树节点对应一个数据页，在一次页面读取中获得多个索引关键字。

##### 4. B+ 树（B+ Tree）

B+ 树是数据库索引中广泛采用的多路平衡树结构。



```mermaid
flowchart TD
    n1["[30 | 60]"]
    n2["/ | \"]
    n3["[10|20] [30|40|50] [60|70|80]"]
    n4["└ ┴ ┘"]
    n5["叶子节点链"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



B+ 树具有三个重要特征：

**内部节点主要保存索引关键字和子节点指针。** 一个页面可以容纳更多索引项，从而提高树的分支数量。

**数据记录或对应的数据定位信息集中在叶子节点。** 查询路径相对稳定。

**叶子节点按照关键字顺序组织并相互连接。** 非常适合范围查询和顺序扫描。

例如：

```sql
SELECT *
FROM agent_runs
WHERE id BETWEEN 1000 AND 2000;
```

B+ 树可以先定位到 1000，再沿着叶子节点顺序查找后续数据。

##### 5. 四种数据结构对比

| 数据结构 | 查找复杂度 | 范围查询 | 磁盘访问适应性 |
|--------|--------|--------|--------|
| 哈希表 | 平均 O(1) | 较差 | 视实现而定 |
| 红黑树 | O(log N) | 支持 | 树层数相对较多 |
| B 树 | O(log N) | 支持 | 好 |
| B+ 树 | O(log N) | 非常适合 | 好 |

数据库选择 B+ 树类结构的核心原因是：

**高分支数量降低树的高度，有序叶子节点支持范围查询，基于页的组织方式能够减少磁盘 I/O。**

#### 三、聚簇索引、非聚簇索引与回表

这是 PostgreSQL 和 MySQL 在底层存储机制上非常重要的区别。

虽然两者都广泛使用 B-tree 类索引，但表数据的组织方式不同。

##### 1. MySQL InnoDB：聚簇索引

聚簇索引（Clustered Index）是指索引结构与完整数据记录组织在一起。

MySQL InnoDB 通常使用主键作为聚簇索引。



```mermaid
flowchart TD
    n1["主键索引"]
    n2["[100 | 200]"]
    n3["/ \"]
    n4["┌ ┐ ┌ ┐"]
    n5["id: 101 id: 201"]
    n6["name: A name: B"]
    n7["status: 1 status: 0"]
    n8["完整记录 完整记录"]
    n9["└ ┘ └ ┘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



叶子节点保存完整的数据行。

因此，按照主键查询：

```sql
SELECT *
FROM users
WHERE id = 1001;
```

找到主键索引的叶子节点，就找到了完整记录。

一张 InnoDB 表只能拥有一个聚簇索引，因为完整数据行只能按照一种聚簇结构组织。

如果没有显式主键，InnoDB 会尝试选择合适的非空唯一索引；如果仍然没有，则生成隐藏的行标识作为聚簇索引。

##### 2. MySQL 二级索引（Secondary Index）

假设为邮箱字段创建索引：

```sql
CREATE INDEX idx_users_email
ON users(email);
```

二级索引的叶子节点通常保存索引字段和对应的主键值。



```text
id = 1001
```

```mermaid
flowchart TD
    n1["Email 二级索引"]
    n2["[邮箱索引]"]
    n3["alice@example.com"]
    n4["主键聚簇索引"]
    n5["完整用户记录"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



如果执行：

```sql
SELECT *
FROM users
WHERE email = 'alice@example.com';
```

数据库通常需要进行两次索引查找：

1. 根据 email 二级索引找到主键 ID。
2. 根据主键 ID 查询聚簇索引，获得完整记录。

第二次查找就是 MySQL 面试中经常提到的**回表（Table Lookup）**。[[MySQL :: MySQL 8.0 Reference Manual :: 17.6.2.1 Clustered and Secondary Indexes](https://dev.mysql.com/doc/refman/8.0/en/innodb-index-types.html?utm_source=chatgpt.com)]

##### 3. PostgreSQL：Heap Table 堆表

PostgreSQL 的组织方式与 InnoDB 不同。

它将表数据和索引数据分开存储。

|  |
|---|
|  |
|  |


TID（Tuple Identifier）用于定位堆表中的元组位置，包含数据块编号和块内条目编号。

在 PostgreSQL 中，主键索引和普通索引通常都通过 TID 定位堆表记录。

因此：



```mermaid
flowchart TD
    n1["MySQL InnoDB："]
    n2["普通索引 主键索引 完整数据"]
    n3["PostgreSQL："]
    n4["索引 TID 堆表数据"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



PostgreSQL 也提供 `CLUSTER` 命令，可以按照指定索引重新组织表数据，但后续写入不会持续自动维持这种物理排序。

##### 4. PostgreSQL 与 MySQL 存储对比

| 对比维度 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 表数据组织 | Heap Table | 聚簇索引 |
| 主键索引叶子节点 | 索引键及元组定位信息 | 完整数据行 |
| 普通索引叶子节点 | 索引键及 TID | 索引键及主键值 |
| 获取完整数据 | 访问堆表 | 必要时访问聚簇索引 |
| 主键长度影响 | 主要影响相关索引 | 还会影响其他二级索引空间 |
| 物理组织 | 与索引相对独立 | 由聚簇索引组织 |

这也是 MySQL InnoDB 经常推荐使用紧凑、趋势递增主键的原因之一。

#### 四、单列索引与联合索引

##### 1. 单列索引

单列索引只包含一个索引字段。

```sql
CREATE INDEX idx_runs_tenant
ON agent_runs(tenant_id);
```

适合查询：

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = 1001;
```

但实际业务经常涉及多个查询条件。

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = 1001
  AND status = 'running'
ORDER BY created_at DESC
LIMIT 20;
```

如果只对 tenant_id 建立索引，数据库可能仍然需要筛选大量运行记录，然后进行排序。

##### 2. 联合索引（Composite Index）

联合索引包含多个索引字段。

```sql
CREATE INDEX idx_runs_tenant_status_time
ON agent_runs (
    tenant_id,
    status,
    created_at DESC
);
```

联合索引按照字段顺序组织数据。

例如：

```text
tenant_id    status       created_at
──────────────────────────────────────
1001         failed       12-13
1001         failed       12-12
1001         running      12-13
1001         running      12-11
1001         succeeded    12-12
1002         failed       12-13
1002         running      12-12
```

排序规则为：



```mermaid
flowchart TD
    n1["先按照 tenant_id 排序"]
    n2["tenant_id 相同，再按照 status 排序"]
    n3["前两者相同，再按照 created_at 排序"]
    n1 --> n2
    n2 --> n3
```



因此联合索引的字段顺序非常重要。

##### 3. 最左前缀原则

假设存在联合 B-tree 索引：

```sql
CREATE INDEX idx_abc ON demo(a, b, c);
```

索引按照 a、b、c 的顺序组织。

| 查询条件 | 通常的索引利用情况 |
|--------|--------|
| WHERE a = 1 | 高效利用前缀 |
| WHERE a = 1 AND b = 2 | 高效利用前两列 |
| WHERE a = 1 AND b = 2 AND c = 3 | 高效利用全部列 |
| WHERE a = 1 AND c = 3 | 可以利用 a，c 进一步筛选 |
| WHERE b = 2 | 通常难以直接缩小索引扫描范围 |
| WHERE c = 3 | 通常难以直接缩小索引扫描范围 |

最左前缀原则的本质是：联合索引首先按照最左侧字段排序，缺少前导字段条件时，后续字段通常无法直接形成连续的搜索范围。

需要理解的是，现代 PostgreSQL 和 MySQL 还存在 Skip Scan（跳跃扫描）等优化机制。PostgreSQL 18 引入了多列 B-tree 的 Skip Scan，可以在前导列不同值较少等情况下有效利用后续列。最终是否使用索引由查询优化器决定。[[PostgreSQL: Documentation: 19: 11.3. Multicolumn Indexes](https://www.postgresql.org/docs/19/indexes-multicolumn.html?utm_source=chatgpt.com); [PostgreSQL: Feature Description](https://www.postgresql.org/about/featurematrix/detail/skip-scan-on-multicolumn-b-tree-indexes/?utm_source=chatgpt.com); [PostgreSQL: Documentation: 15: 11.3. Multicolumn Indexes](https://www.postgresql.org/docs/15/indexes-multicolumn.html?utm_source=chatgpt.com)]

##### 4. WHERE 条件顺序会影响联合索引吗？

以下两条 SQL 通常能够使用相同的索引：

```sql
WHERE tenant_id = 1001
  AND status = 'running'
```

```sql
WHERE status = 'running'
  AND tenant_id = 1001
```

SQL 优化器能够分析查询条件。

真正重要的是：

```text
CREATE INDEX 中的字段顺序
```

而不是：



WHERE 中条件的书写顺序



##### 5. 联合索引遇到范围查询

假设索引为：

```sql
CREATE INDEX idx_abc ON demo(a, b, c);
```

查询：

```sql
SELECT *
FROM demo
WHERE a = 1
  AND b > 10
  AND c = 5;
```

通常可以通过 `a = 1` 和 `b > 10` 确定主要扫描范围。

但是在不同 b 值对应的数据中，c 又会分别重新排序，因此 c 通常难以进一步将整个扫描范围缩小为一个连续区间。

数据库仍然可以利用索引中的 c 值进行过滤，减少不必要的数据访问。

可以归纳为：

**等值条件通常放在联合索引前面，范围查询和排序字段根据查询需求放在后面。**

##### 6. 联合索引字段如何排序？

需要综合考虑三个因素：

- 查询中经常出现的等值条件。
- 范围查询与排序要求。
- 其他查询能否复用索引前缀。

例如：

```sql
WHERE tenant_id = 1001
  AND agent_id = 2001
  AND created_at >= :start_time

ORDER BY created_at DESC
```

适合建立：

```sql
CREATE INDEX idx_runs_tenant_agent_time
ON agent_runs (
    tenant_id,
    agent_id,
    created_at DESC
);
```

虽然 tenant_id 的区分度可能没有 agent_id 高，但它是多租户查询的常用过滤条件，放在前面能够服务更多查询。

因此联合索引设计不能简单地按照字段区分度从高到低排列。

#### 五、覆盖索引与索引下推

##### 1. 覆盖索引（Covering Index）

如果查询所需的数据全部包含在索引中，就可能直接从索引获取结果，避免额外访问完整数据行。

假设存在索引：

```sql
CREATE INDEX idx_runs_agent_status
ON agent_runs(agent_id, status);
```

查询：

```sql
SELECT agent_id, status
FROM agent_runs
WHERE agent_id = 1001;
```

查询条件和返回字段都存在于索引中。



```mermaid
flowchart TD
    n1["普通索引查询："]
    n2["索引 数据表 返回结果"]
    n3["覆盖索引查询："]
    n4["索引 直接返回结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



覆盖索引可以显著减少数据页访问次数。

##### 2. PostgreSQL：Index Only Scan

PostgreSQL 支持通过 `INCLUDE` 将一些只用于返回结果的字段附加到索引中。

```sql
CREATE INDEX idx_runs_query
ON agent_runs(agent_id, created_at DESC)
INCLUDE (status, token_usage);
```

查询：

```sql
SELECT
    created_at,
    status,
    token_usage
FROM agent_runs
WHERE agent_id = 1001
ORDER BY created_at DESC
LIMIT 20;
```

其中：



**索引键**：agent_id、created_at

**附加字段**：status、token_usage



附加字段可以用于返回查询结果，但不负责 B-tree 搜索和排序。

PostgreSQL 还有 MVCC 可见性检查，因此即使查询字段全部位于索引中，也可能需要访问堆表。

数据库通过 Visibility Map（可见性映射）判断哪些数据页可以省略堆表可见性检查。

在执行计划中，可以观察：

```text
Index Only Scan
Heap Fetches: 0
```

`Heap Fetches: 0` 表示本次扫描没有为了确认可见性而访问堆表。[[PostgreSQL: Documentation: 18: 11.9. Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 15: 11.9. Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/15/indexes-index-only-scans.html?utm_source=chatgpt.com)]

##### 3. MySQL：索引条件下推（ICP）

ICP（Index Condition Pushdown）是 MySQL InnoDB 的一个重要查询优化机制。

假设存在二级索引：

```sql
CREATE INDEX idx_abc
ON demo(a, b, c);
```

执行：

```sql
SELECT *
FROM demo
WHERE a = 1
  AND b > 10
  AND c = 5;
```

没有索引条件下推时，可能先根据 a、b 查找索引记录，再回表获取完整数据，然后判断 c 是否符合条件。

有 ICP 时，可以在二级索引中直接判断 c 是否等于 5，只对符合条件的记录进行回表。



```mermaid
flowchart TD
    n1["没有ICP："]
    n2["扫描1000条索引记录"]
    n3["回表1000次"]
    n4["过滤后剩余100条"]
    n5["使用ICP："]
    n6["在索引层过滤"]
    n7["只回表100次"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



以上数量为原理示例。

MySQL 执行计划中经常见到：

| Extra 字段 | 含义 |
|--------|--------|
| Using index | 使用覆盖索引 |
| Using index condition | 使用索引条件下推 |

两者的核心区别是：

**覆盖索引尽可能消除回表，索引条件下推减少不必要的回表。** [[MySQL :: MySQL 8.0 Reference Manual :: 10.2.1.6 Index Condition Pushdown Optimization](https://dev.mysql.com/doc/refman/8.0/en/index-condition-pushdown-optimization.html?ff=nopfpls&utm_source=chatgpt.com); [MySQL :: MySQL 8.4 Reference Manual :: 10.8.2 EXPLAIN Output Format](https://dev.mysql.com/doc/refman/8.4/en/explain-output.html?trk=article-ssr-frontend-pulse_little-text-block&utm_source=chatgpt.com)]

#### 六、PostgreSQL 的索引类型

PostgreSQL 支持多种索引结构，可以根据数据特征选择不同索引。

| 索引类型 | 核心特点 | 适用场景 |
|--------|--------|--------|
| B-tree | 有序多路搜索树 | 等值、范围、排序 |
| Hash | 基于哈希映射 | 等值查询 |
| GIN | 倒排索引 | JSONB、数组、全文检索 |
| GiST | 通用搜索树框架 | 空间数据、范围类型 |
| SP-GiST | 空间分区搜索结构框架 | 特定空间和前缀查询 |
| BRIN | 数据块范围摘要 | 大规模、有序日志数据 |

现阶段最需要掌握的是 **B-tree 和 GIN**，其次了解 BRIN、GiST 的用途。[[PostgreSQL: Documentation: 18: 11.2. Index Types](https://www.postgresql.org/docs/18/indexes-types.html?utm_source=chatgpt.com)]

##### 1. B-tree 索引

PostgreSQL 默认的索引类型。

```sql
CREATE INDEX idx_runs_time
ON agent_runs(created_at);
```

适合：

```sql
WHERE id = 1001

WHERE score >= 0.8

WHERE created_at BETWEEN :start AND :end

ORDER BY created_at DESC
```

绝大多数普通业务字段使用 B-tree 就可以满足需求。

##### 2. GIN：倒排索引

GIN（Generalized Inverted Index）特别适合一个字段包含多个可检索元素的场景。

其核心思想与你之前学习的 RAG 稀疏检索和倒排索引非常相似。



```mermaid
flowchart TD
    n1["原始文档："]
    n2["Doc1：Redis PostgreSQL"]
    n3["Doc2：Redis Python"]
    n4["Doc3：PostgreSQL Agent"]
    n5["倒排索引："]
    n6["Redis Doc1, Doc2"]
    n7["PostgreSQL Doc1, Doc3"]
    n8["Python Doc2"]
    n9["Agent Doc3"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



传统索引主要通过字段值定位记录，倒排索引则可以通过字段内部包含的元素定位记录。

例如为 JSONB 参数创建 GIN 索引：

```sql
CREATE INDEX idx_tool_arguments
ON tool_calls USING GIN(arguments);
```

执行查询：

```sql
SELECT *
FROM tool_calls
WHERE arguments @> '{"language": "python"}';
```

可以通过 GIN 索引加快包含关系查询。

PostgreSQL 全文检索也可以使用 GIN：

```sql
CREATE INDEX idx_docs_fts
ON documents
USING GIN (
    to_tsvector('english', content)
);
```

查询：

```sql
SELECT *
FROM documents
WHERE to_tsvector('english', content)
      @@ plainto_tsquery('english', 'redis database');
```

这可以作为 PostgreSQL 实现全文检索的基础。中文文本则需要结合相应分词方案。

GIN 的代价是一个数据行可能生成多个索引项，因此写入和更新成本可能较高。[[PostgreSQL: Documentation: 18: 65.4. GIN Indexes](https://www.postgresql.org/docs/current/gin.html?utm_source=chatgpt.com)]

##### 3. BRIN：块范围索引

BRIN（Block Range Index）适合特别大的、数据值与物理存储位置具有较强相关性的表。

例如按照时间不断追加的 Agent 执行日志：



数据块范围       时间范围摘要 ────────────────────────────── Block 0~127     12月01日~12月03日 Block 128~255   12月04日~12月06日 Block 256~383   12月07日~12月10日 Block 384~511   12月11日~12月13日



查询最近两天的日志时，可以直接排除前面大部分数据块。

```sql
CREATE INDEX idx_events_time_brin
ON agent_events USING BRIN(created_at);
```

BRIN 不需要为每条记录保存独立索引项，因此索引体积通常很小，但定位精度低于 B-tree，需要进一步扫描符合摘要条件的数据块。

| 对比 | B-tree | BRIN |
|--------|--------|--------|
| 索引粒度 | 记录级 | 数据块范围级 |
| 索引大小 | 相对较大 | 通常很小 |
| 定位精度 | 高 | 较粗 |
| 适用场景 | 普通业务查询 | 海量时间序列、追加式日志 |

##### 4. GiST 与向量索引

GiST 是一种通用索引框架，常用于地理空间、区间重叠等复杂查询。

AI 应用中常见的向量索引 HNSW、IVFFlat，则可以通过 PostgreSQL 的 pgvector 扩展提供。



```mermaid
flowchart TD
    n1["普通业务查询 B-tree"]
    n2["关键词与JSON查询 GIN"]
    n3["海量时间日志 BRIN"]
    n4["地理空间查询 GiST"]
    n5["向量相似度检索 pgvector HNSW / IVFFlat"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



向量索引将在第七阶段与 Qdrant 的检索方案一起学习。

#### 七、部分索引与表达式索引

这两个功能是 PostgreSQL 非常实用的特色。

##### 1. 部分索引（Partial Index）

普通索引会为表中所有满足索引定义的记录建立索引项。

部分索引只对满足指定条件的数据建立索引。

例如 AgentHub 有 100 万条任务记录：



已完成：990000条

待执行：8000条

执行中：2000条



Worker 最关心的只是待执行任务，可以创建：

```sql
CREATE INDEX idx_pending_runs
ON agent_runs(created_at, id)
WHERE status = 'pending';
```

查询：

```sql
SELECT id
FROM agent_runs
WHERE status = 'pending'
ORDER BY created_at, id
LIMIT 20;
```

部分索引只维护待执行记录，因此可以减少索引体积和维护成本。

其使用条件是数据库优化器能够判断查询条件满足索引定义中的过滤条件。

第二阶段学习的软删除也可以使用部分唯一索引：

```sql
CREATE UNIQUE INDEX uq_active_agent_name
ON agents(tenant_id, name)
WHERE deleted_at IS NULL;
```

##### 2. 表达式索引（Expression Index）

假设用户邮箱不区分大小写：

```sql
SELECT *
FROM users
WHERE LOWER(email) = 'alice@test.com';
```

普通 email 索引按照原始字符串建立，通常无法直接高效定位 LOWER(email) 的结果。

可以建立表达式索引：

```sql
CREATE INDEX idx_users_lower_email
ON users(LOWER(email));
```

也可以针对 JSONB 中的固定字段创建索引：

```sql
CREATE INDEX idx_tool_language
ON tool_calls ((arguments ->> 'language'));
```

查询：

```sql
SELECT *
FROM tool_calls
WHERE arguments ->> 'language' = 'python';
```

如果经常查询某一个 JSONB 字段，表达式 B-tree 索引可能比为整个 JSONB 建立 GIN 索引更加紧凑。

这体现了索引设计的一个重要原则：**让索引结构与实际查询表达式匹配。**

#### 八、索引失效与索引选择

面试中经常听到“哪些情况会导致索引失效”，实际上需要区分两类问题：



第一类：查询条件无法有效匹配索引结构。

第二类：索引可以使用，但优化器认为全表扫描成本更低。



##### 1. 对索引字段进行函数计算

例如 created_at 已经建立普通 B-tree 索引：

```sql
SELECT *
FROM agent_runs
WHERE DATE(created_at) = '2026-12-13';
```

由于查询条件对索引字段进行了函数计算，数据库通常无法直接利用原始时间索引定位连续范围。

可以改为：

```sql
SELECT *
FROM agent_runs
WHERE created_at >= '2026-12-13 00:00:00+08'
  AND created_at <  '2026-12-14 00:00:00+08';
```

这样可以直接利用时间索引进行范围查询。

对于 TIMESTAMPTZ 字段，需要按照业务所使用的时区确定时间边界。

##### 2. 隐式类型转换

假设 external_id 是字符串字段：

```sql
WHERE external_id = '1001'
```

如果查询中使用不同类型的数据，可能产生隐式类型转换，导致索引无法有效使用。在 PostgreSQL 中，某些不兼容类型的比较甚至会直接报错。

解决方式是保证查询参数与数据库字段类型一致，尤其是在 SQLAlchemy 中正确绑定参数类型。

##### 3. LIKE 前导通配符

```sql
WHERE name LIKE 'Research%'
```

这种查询具有确定的字符串前缀，在合适的排序规则或索引操作符类下可以利用 B-tree 索引。

而：

```sql
WHERE name LIKE '%Research%'
```

前面存在通配符，普通 B-tree 通常无法确定有效的搜索范围。

PostgreSQL 可以通过 `pg_trgm` 扩展实现模糊搜索优化。

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX idx_agents_name_trgm
ON agents USING GIN(name gin_trgm_ops);
```

这样可以加速很多包含式 LIKE、ILIKE 查询。

适合 Agent 名称搜索、题库搜索、文档标题搜索等场景。

##### 4. 不满足联合索引前导条件

例如存在：

```sql
CREATE INDEX idx_runs
ON agent_runs(tenant_id, status, created_at);
```

但查询只使用：

```sql
WHERE created_at >= :start_time
```

通常无法充分发挥联合索引的搜索效率。

如果系统存在大量跨租户的时间范围统计，可以单独建立时间索引，或者根据数据规模考虑 BRIN。

##### 5. 查询结果占整张表比例过高

假设 100 万条任务中，有 98 万条是 succeeded。

执行：

```sql
SELECT *
FROM agent_runs
WHERE status = 'succeeded';
```

即使 status 存在索引，数据库也可能选择全表扫描。

原因是通过索引读取 98 万条记录，可能产生大量额外的随机页面访问，而顺序扫描整张表反而更加高效。

这涉及两个概念：

| 概念 | 含义 |
|--------|--------|
| Cardinality（基数） | 字段包含多少种不同的值 |
| Selectivity（选择率） | 查询条件预计匹配的数据比例 |

能够过滤掉大量记录的查询条件通常更适合使用索引。

低基数字段也有建立索引的价值，例如只有 1% 的任务处于 pending 状态，此时根据 pending 查询仍然具有很好的过滤效果。

##### 6. OR、NOT IN、IS NULL 是否会导致索引失效？

这些条件都可能使用索引。

例如 PostgreSQL 可以将多个单列索引的查询结果通过 BitmapOr 或 BitmapAnd 组合起来。

```sql
WHERE agent_id = 1001
   OR user_id = 2001;
```

对于此类问题，应结合索引类型、数据分布和执行计划进行判断。

##### 常见问题归纳

| 查询方式 | 优化思路 |
|--------|--------|
| 对字段使用函数 | 改写查询或创建表达式索引 |
| 类型转换 | 保持参数与字段类型一致 |
| 前导模糊匹配 | 使用 pg_trgm 等适合的索引 |
| 缺少联合索引前导条件 | 调整索引结构 |
| 返回数据过多 | 减少查询范围或接受顺序扫描 |
| 数据分布发生变化 | 更新优化器统计信息 |

真正判断索引是否发挥作用的方法，是查看 SQL 执行计划。

#### 九、EXPLAIN 与 EXPLAIN ANALYZE

这是本阶段最重要的实战工具。

##### 1. 查询优化器是什么？

当我们编写一条 SQL：

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = 1001
  AND status = 'pending';
```

我们只描述需要什么数据，没有明确规定数据库必须如何查找。

查询优化器（Query Optimizer）负责选择执行方式。



```mermaid
flowchart TD
    n1["SQL"]
    n2["语法解析"]
    n3["语义分析与查询重写"]
    n4["查询优化器"]
    n5["├ 方案A：全表扫描"]
    n6["├ 方案B：索引扫描"]
    n7["└ 方案C：位图扫描"]
    n8["选择估计成本较低的执行计划"]
    n9["执行器"]
    n10["返回结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



优化器需要根据表大小、索引、数据分布、预计返回行数以及 I/O 成本等因素进行决策。

##### 2. EXPLAIN

EXPLAIN 可以查看数据库预计采用的执行计划。

```sql
EXPLAIN
SELECT *
FROM agent_runs
WHERE tenant_id = 1001;
```

示例输出：

```text
Index Scan using idx_runs_tenant on agent_runs
  (cost=0.42..215.30 rows=120 width=96)
  Index Cond: (tenant_id = 1001)
```

| 字段 | 含义 |
|--------|--------|
| Index Scan | 扫描方式 |
| cost=0.42 | 预计产生第一条结果的成本 |
| cost=215.30 | 预计完成节点全部输出的成本 |
| rows=120 | 预计输出的记录数量 |
| width=96 | 预计每行平均字节数 |
| Index Cond | 用于索引扫描的条件 |

这里的 cost 是数据库内部估算的相对成本单位，不能直接理解为毫秒。

##### 3. EXPLAIN ANALYZE

EXPLAIN ANALYZE 会实际执行 SQL，并记录真实执行情况。

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM agent_runs
WHERE tenant_id = 1001;
```

示例输出：

```text
Index Scan using idx_runs_tenant on agent_runs
  (cost=0.42..215.30 rows=120 width=96)
  (actual time=0.03..0.85 rows=118 loops=1)

  Index Cond: (tenant_id = 1001)
  Buffers: shared hit=40 read=3

Planning Time: 0.20 ms
Execution Time: 0.93 ms
```

| 字段 | 含义 |
|--------|--------|
| actual time | 实际启动与完成时间，单位毫秒 |
| rows | 实际每次执行输出的平均行数 |
| loops | 当前节点被执行的次数 |
| shared hit | 命中 PostgreSQL 共享缓冲区的次数 |
| shared read | 需要将数据块读入共享缓冲区的次数 |
| Planning Time | 查询规划耗时 |
| Execution Time | 查询执行耗时 |

shared read 也可能由操作系统的 Page Cache 满足，因此不一定对应实际物理磁盘读取。

`EXPLAIN ANALYZE` 会真正执行 INSERT、UPDATE 和 DELETE 等写入语句。分析这些操作时，可以在测试环境中执行，或者在事务内进行分析后回滚。

```sql
BEGIN;

EXPLAIN ANALYZE
UPDATE agent_runs
SET status = 'cancelled'
WHERE id = :run_id;

ROLLBACK;
```

##### 4. 如何阅读执行计划？

重点观察以下五个方面。

| 观察内容 | 可能发现的问题 |
|--------|--------|
| 扫描方式 | 是否扫描了大量不必要的数据 |
| 估计行数与实际行数 | 优化器是否错误估计数据分布 |
| Rows Removed by Filter | 是否存在大量无效过滤 |
| Sort Method | 排序是否发生磁盘溢写 |
| loops、BUFFERS | 是否存在大量重复扫描或页面访问 |

例如：

```text
Seq Scan on agent_runs
  (actual time=0.02..850.00 rows=20 loops=1)

  Filter: (status = 'pending')
  Rows Removed by Filter: 999980

Execution Time: 850.10 ms
```

这意味着为了获取 20 条记录，数据库扫描了约 100 万条数据。

如果 pending 记录占比很低，可以考虑 B-tree 索引或部分索引。

#### 十、PostgreSQL 四种常见扫描方式

##### 1. Sequential Scan：顺序扫描

```mermaid
flowchart TD
    n1["Heap Table"]
    n2["扫描Page 1"]
    n1 --> n2
    n3["扫描Page 2"]
    n1 --> n3
    n4["扫描Page 3"]
    n1 --> n4
    n5["..."]
    n1 --> n5
```

直接按照数据页遍历整张表。

适合小表、查询大量记录以及缺乏有效索引的场景。

##### 2. Index Scan：索引扫描



```mermaid
flowchart TD
    n1["B-tree 索引"]
    n2["获取TID"]
    n3["访问对应堆表记录"]
    n1 --> n2
    n2 --> n3
```



适合少量数据的精确查询、范围查询和利用索引顺序获取少量结果的场景。

##### 3. Index Only Scan：仅索引扫描



```mermaid
flowchart TD
    n1["索引包含全部所需字段"]
    n2["检查Visibility Map"]
    n3["尽可能直接返回结果"]
    n1 --> n2
    n2 --> n3
```



适合覆盖查询，尤其是变化频率较低、可见性映射较为完整的数据。

##### 4. Bitmap Heap Scan：位图堆表扫描

这是 PostgreSQL 中很有特点的一种扫描方式。

假设索引查找发现目标记录分布在多个数据页中：



索引扫描顺序：

Page 10 Page 3 Page 10 Page 5 Page 3



如果逐条回表，可能重复访问同一个数据页。

Bitmap Scan 会先将需要访问的位置整理成位图，再按照数据块组织堆表访问。



```mermaid
flowchart TD
    n1["Bitmap Index Scan"]
    n2["收集需要访问的位置"]
    n3["Bitmap Heap Scan"]
    n4["├ Page 3"]
    n5["├ Page 5"]
    n6["└ Page 10"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



这样可以减少重复访问和随机 I/O 开销。

它还可以组合多个索引：



```mermaid
flowchart TD
    n1["tenant_id 索引 Bitmap A"]
    n2["Bitmap AND"]
    n3["status 索引 Bitmap B"]
    n4["访问目标数据页"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



##### 扫描方式总结

| 扫描方式 | 典型适用场景 |
|--------|--------|
| Seq Scan | 小表或读取大量数据 |
| Index Scan | 少量匹配记录、有序查询 |
| Index Only Scan | 索引覆盖全部查询字段 |
| Bitmap Heap Scan | 中等数量、分散的匹配记录 |

可以将它们理解为数据库针对不同数据访问规模所采用的不同策略。

#### 十一、JOIN 的三种底层执行算法

第一阶段学习了 INNER JOIN 和 LEFT JOIN，那些属于 SQL 的逻辑连接类型。

这一阶段学习 JOIN 在数据库内部如何真正执行。

##### 1. Nested Loop Join：嵌套循环连接

其思想与你编写双重循环类似。

```python
for a in table_a:
    for b in table_b:
        if a.id == b.agent_id:
            result.append((a, b))
```

普通嵌套循环的复杂度为：

$$
O(NM)
$$

如果内表存在索引，就可以将内层遍历替换成索引查找。



```mermaid
flowchart TD
    n1["读取外表一行"]
    n2["通过内表索引查找匹配记录"]
    n3["输出结果"]
    n1 --> n2
    n2 --> n3
```



适合外表结果集较小、内表具有合适索引的场景。

例如查询某个用户的 10 个 Agent，再查询这些 Agent 的运行记录。

##### 2. Hash Join：哈希连接

先选择一个输入数据集构建哈希表，再扫描另一个输入数据集进行匹配。



```mermaid
flowchart TD
    n1["表A"]
    n2["构建哈希表"]
    n3["├ agent_id=1 Record A"]
    n4["├ agent_id=2 Record B"]
    n5["└ agent_id=3 Record C"]
    n6["表B 根据关联字段查找"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



理想情况下，时间复杂度接近：

$$
O(N+M)
$$

实际成本还受到匹配结果数量、哈希冲突和内存容量等因素影响。

Hash Join 适合两个较大数据集之间的等值连接，例如根据 agent_id 关联大量运行记录和 Agent 信息。

如果哈希表无法全部放入内存，数据库可能将部分数据分批写入磁盘。

##### 3. Merge Join：归并连接

Merge Join 利用两个数据集按照连接字段有序排列的特点，通过双指针进行匹配。



```mermaid
flowchart TD
    n1["表A：1 2 3 5 7"]
    n2["表B：1 3 4 5 8"]
    n1 --> n2
```



比较两个当前位置的值：



```mermaid
flowchart TD
    n1["相等 输出匹配结果"]
    n2["左侧较小 移动左指针"]
    n3["右侧较小 移动右指针"]
    n1 --> n2
    n2 --> n3
```



这与力扣中的合并有序数组、双指针算法是相似的。

如果两个输入已经有序，连接过程可以非常高效；否则需要额外排序。

##### 三种 JOIN 算法对比

| 算法 | 核心机制 | 适合场景 |
|--------|--------|--------|
| Nested Loop | 循环查找匹配项 | 小结果集、索引查找 |
| Hash Join | 哈希表匹配 | 大规模等值连接 |
| Merge Join | 有序数据归并 | 两侧有序的数据连接 |

数据库根据数据规模、索引、排序状态和内存情况自动选择执行算法。

#### 十二、深分页问题与游标分页

这部分在实际后端开发和面试中都非常重要。

##### 1. OFFSET 分页

```sql
SELECT *
FROM agent_runs
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
```

这条 SQL 需要跳过前 100000 条记录，再返回后面的 20 条记录。



```mermaid
flowchart TD
    n1["第1页："]
    n2["扫描20条 返回20条"]
    n3["深分页："]
    n4["扫描并跳过100000条"]
    n5["返回20条"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



即使存在索引，数据库通常也需要遍历并跳过 OFFSET 对应的记录。

随着页码增加，查询成本可能持续上升。

##### 2. Keyset Pagination：键集分页

也经常称为游标分页（Cursor Pagination）。

假设上一页最后一条记录为：

```text
created_at = 2026-12-12 15:30:00

id = 10001
```

下一页直接从该位置继续查询。

```sql
SELECT *
FROM agent_runs
WHERE (created_at, id) < (:last_time, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

对应索引：

```sql
CREATE INDEX idx_runs_cursor
ON agent_runs(created_at DESC, id DESC);
```

数据库可以通过索引直接定位上一页结束的位置，而不必重新跳过前面所有记录。

这里使用 SQL 行值比较，实现按照 created_at 和 id 的字典序进行筛选。

如果任务 ID 使用 UUID，同样可以作为稳定的第二排序字段。

##### 3. 两种分页方式对比

| 对比维度 | OFFSET 分页 | 游标分页 |
|--------|--------|--------|
| 实现复杂度 | 低 | 较低 |
| 深分页性能 | 可能持续下降 | 通常比较稳定 |
| 随机跳页 | 支持 | 不方便 |
| 数据新增导致位置偏移 | 容易发生 | 通常影响较小 |
| 典型场景 | 普通管理后台 | 对话历史、执行日志、信息流 |

对于 AgentHub 的运行历史、工具调用轨迹和 Interview-Forge 的判题提交记录，可以优先考虑游标分页。

#### 十三、慢 SQL 排查与查询优化

实际工作中，不能仅仅通过阅读 SQL 判断性能，需要结合数据库运行状态进行分析。

##### 1. 慢查询统计

PostgreSQL 可以通过 `pg_stat_statements` 扩展收集 SQL 执行统计。

```sql
SELECT
    query,
    calls,
    total_exec_time,
    mean_exec_time,
    rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;
```

它通常需要提前在数据库配置中加载，并创建相应扩展。

重点关注：

| 指标 | 含义 |
|--------|--------|
| calls | SQL 执行次数 |
| total_exec_time | 累计执行时间 |
| mean_exec_time | 平均执行时间 |
| rows | 累计返回或影响的行数 |

某条 SQL 单次只需要 5ms，但每秒执行 1000 次，也可能成为系统的重要性能瓶颈。

##### 2. 当前连接与锁等待

通过 `pg_stat_activity` 查看当前正在执行的 SQL：

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE state = 'active';
```

如果发现大量 Lock 等待，就需要进一步分析事务和锁竞争，而不是单纯增加索引。

##### 3. ANALYZE 更新统计信息

优化器需要了解表的行数、字段值分布、NULL 比例和不同值数量等信息。

如果数据分布发生较大变化，统计信息不准确，优化器可能选择不合适的执行计划。

可以通过：

```sql
ANALYZE agent_runs;
```

更新统计信息。

PostgreSQL 的 autovacuum 机制通常也会自动执行相关统计维护工作。

##### 4. 生产环境索引创建

在大型业务表上建立索引可能影响正常写入。

PostgreSQL 支持：

```sql
CREATE INDEX CONCURRENTLY idx_runs_time
ON agent_runs(created_at);
```

它允许索引构建期间正常进行大部分数据读写，但通常需要更多时间，并且不能放在普通事务块中执行。

这一功能在 Alembic 数据库迁移时非常有价值。

##### 5. 慢 SQL 的完整排查流程

```text
发现接口响应缓慢
       │
       ▼
确认数据库是否为瓶颈
       │
       ├── 连接池耗尽？
       ├── 锁等待？
       └── SQL执行缓慢？
               │
               ▼
      pg_stat_statements
               │
               ▼
        找到高成本SQL
               │
               ▼
     EXPLAIN ANALYZE + BUFFERS
               │
               ├── 扫描过多数据
               ├── 索引设计不合理
               ├── JOIN重复执行
               ├── 排序发生磁盘溢写
               └── 行数估计不准确
                       │
                       ▼
              针对原因进行优化
                       │
                       ▼
                对比优化前后指标
```

对于实际项目，优先优化高频、高累计耗时的 SQL，并结合接口 P95、P99 延迟评价整体效果。

### 第二部分：结合自己的 AI Agent 项目

#### 十四、AgentHub 的索引设计

索引设计应该从系统的实际查询需求出发，而不是从数据库字段出发。

下面以 AgentHub 的业务场景构建一套参考索引方案。

##### 场景一：查询用户的 Agent 运行历史

```sql
SELECT id, status, created_at
FROM agent_runs
WHERE tenant_id = :tenant_id
  AND agent_id = :agent_id
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

推荐索引：

```sql
CREATE INDEX idx_runs_history
ON agent_runs(
    tenant_id,
    agent_id,
    created_at DESC,
    id DESC
)
INCLUDE (status);
```

这里同时利用了：

```mermaid
flowchart TD
    n1["tenant_id、agent_id"]
    n2["等值条件定位"]
    n1 --> n2
    n3["created_at、id"]
    n4["排序与游标分页"]
    n3 --> n4
    n5["status"]
    n6["覆盖查询"]
    n5 --> n6
```

一条联合索引可以同时服务过滤、排序、分页和结果返回。

##### 场景二：Worker 领取待执行评测任务

```sql
SELECT id
FROM evaluation_runs
WHERE status = 'pending'
ORDER BY created_at, id
LIMIT 10;
```

推荐使用部分索引：

```sql
CREATE INDEX idx_eval_pending
ON evaluation_runs(created_at, id)
WHERE status = 'pending';
```

当任务执行完成后，新版本记录将不再满足部分索引条件，从而使索引主要服务于待执行任务。

下一阶段学习 `FOR UPDATE SKIP LOCKED` 后，就可以将索引优化与多个 Worker 的并发任务领取结合起来。

##### 场景三：查询 Agent 工具调用记录

```sql
SELECT *
FROM tool_calls
WHERE run_id = :run_id
ORDER BY step_index;
```

索引：

```sql
CREATE INDEX idx_tool_calls_run_step
ON tool_calls(run_id, step_index);
```

如果还需要经常根据 JSONB 参数进行动态查询：

```sql
CREATE INDEX idx_tool_arguments
ON tool_calls USING GIN(arguments);
```

前者服务于运行轨迹查询，后者服务于动态参数检索。

##### 场景四：评测结果与指标统计

```sql
SELECT
    model_name,
    AVG(score),
    AVG(latency_ms)
FROM evaluation_results
WHERE evaluation_run_id = :run_id
GROUP BY model_name;
```

可以首先考虑：

```sql
CREATE INDEX idx_eval_results_run
ON evaluation_results(evaluation_run_id);
```

如果查询非常频繁，再评估是否有必要建立包含 model_name、score、latency_ms 的覆盖索引。

对于规模较大的评测统计，还可以考虑预聚合统计表，将已经完成的评测指标提前汇总。

这与你之前 AgentHub 的评分器 Registry、评测结果聚合和多场景指标体系能够很好地结合。

#### 十五、Interview-Forge 的索引设计

在线判题系统中的常见查询，也可以统一使用本阶段学过的索引技术。

| 业务功能 | 查询条件 | 推荐索引 |
|--------|--------|--------|
| 用户提交历史 | user_id + created_at | 联合 B-tree |
| 题目提交记录 | problem_id + created_at | 联合 B-tree |
| 查询通过记录 | user_id + status | 联合索引或部分索引 |
| 判题任务领取 | status = pending | 部分索引 |
| 题目名称搜索 | LIKE '%keyword%' | GIN + pg_trgm |
| 判题用例结果 | submission_id | B-tree |
| 海量执行日志 | created_at | B-tree 或 BRIN |
| 防止重复提交 | user_id + request_id | 联合唯一约束 |

例如统计用户已经解决的题目：

```sql
SELECT COUNT(DISTINCT problem_id)
FROM submissions
WHERE user_id = :user_id
  AND status = 'accepted';
```

可以设计部分索引：

```sql
CREATE INDEX idx_user_accepted_problems
ON submissions(user_id, problem_id)
WHERE status = 'accepted';
```

这样数据库只需要重点扫描已经通过的提交记录。

#### 十六、如何评估索引优化效果？

假设需要优化 AgentHub 的运行历史查询，可以进行以下对照实验。



实验A：无相关索引

实验B：tenant_id 单列索引

实验C：tenant_id + agent_id 联合索引

实验D：联合索引 + 时间排序字段

实验E：联合索引 + INCLUDE覆盖字段



控制数据规模和查询条件一致，分别执行：

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...;
```

记录：

| 指标 | 评估目的 |
|--------|--------|
| Execution Time | SQL 执行性能 |
| P95 / P99 | 高延迟查询是否得到改善 |
| Rows Removed by Filter | 无效扫描是否减少 |
| Shared Buffers | 数据页访问情况 |
| Heap Fetches | 是否减少堆表访问 |
| Index Size | 索引空间成本 |
| INSERT / UPDATE 延迟 | 索引带来的写入代价 |

查看索引大小：

```sql
SELECT pg_size_pretty(
    pg_relation_size('idx_runs_history')
);
```

查看索引使用统计：

```sql
SELECT
    relname,
    indexrelname,
    idx_scan
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

这里提供的是结合你项目业务抽象出的参考设计和实验方案，尚未针对实际仓库中的表结构、现有索引和真实数据量执行性能测试。

对于简历中的数据库优化成果，后续可以使用真实对照实验获取量化结果，而不是仅仅描述使用了 PostgreSQL 索引。

### 第三部分：高频面试题与结构化回答

#### Q1. 什么是数据库索引？索引有什么优缺点？

数据库索引是一种辅助数据访问的数据结构，通过额外存储索引信息，减少查询时需要扫描的数据量。

其主要优势是提高条件查询、范围查询、排序和多表关联的效率，同时可以支持唯一性约束。

其代价是占用额外存储空间，并且在插入、删除和修改数据时需要维护索引。

因此索引设计需要根据查询频率、数据分布和读写比例进行权衡。

#### Q2. 为什么数据库索引使用 B+ 树，而不是红黑树或哈希表？

主要从磁盘 I/O、树结构和查询能力三个方面考虑。

第一，B+ 树采用多路平衡结构，一个节点可以包含大量索引项，因此树的高度较低，可以减少页面访问次数。

第二，B+ 树的内部节点主要保存索引信息，进一步提高了节点的分支数量。

第三，叶子节点按照关键字顺序组织并相互连接，可以高效支持范围查询和排序。

相比之下，红黑树的分支数量较少，树高度相对较高；哈希表虽然适合等值查询，但缺乏有序结构，难以支持范围查询。

因此 B+ 树更适合关系型数据库的综合查询需求。

#### Q3. B 树和 B+ 树有什么区别？

两者都是多路平衡搜索树，主要区别在于数据存储位置和范围访问方式。

B 树的内部节点和叶子节点都可以保存数据或记录定位信息。

B+ 树的内部节点主要保存搜索关键字和子节点指针，数据记录或定位信息集中在叶子节点。

此外，B+ 树的叶子节点通常通过链表连接，可以高效进行范围遍历。

因此 B+ 树通常具有更高的分支数量、更稳定的查询路径和更好的范围查询能力。

#### Q4. 什么是聚簇索引和非聚簇索引？

聚簇索引将表数据与索引结构组织在一起，索引叶子节点保存完整数据行。

MySQL InnoDB 通常使用主键作为聚簇索引，一张表只有一个聚簇索引。

非聚簇索引或二级索引则独立保存索引字段及数据定位信息。

InnoDB 的二级索引通常保存对应主键值，需要获取其他字段时，可以通过主键访问聚簇索引。

PostgreSQL 采用堆表结构，主键索引和普通索引均与表数据分开存储，通过 TID 定位数据行。

#### Q5. 什么是回表？如何减少回表？

在 MySQL InnoDB 中，通过二级索引查询时，如果索引中没有包含全部所需字段，数据库需要根据索引中的主键值再次访问聚簇索引，这个过程称为回表。

减少回表主要有两种方式。

第一，通过覆盖索引将查询所需的字段包含在索引中，尽可能直接从索引获取结果。

第二，通过索引条件下推，在二级索引层提前过滤不满足条件的记录，从而减少回表次数。

PostgreSQL 则可以通过覆盖索引和 Index Only Scan 减少对堆表的访问。

#### Q6. 什么是联合索引？最左前缀原则是什么？

联合索引是由多个字段共同组成的索引，其数据按照索引字段的定义顺序进行组织。

最左前缀原则指查询通常需要从联合 B-tree 索引的最左侧字段开始匹配，才能有效缩小索引扫描范围。

例如索引为 `(a, b, c)`，根据 a、a 和 b，或者 a、b、c 进行查询，通常能够更有效地使用索引。

这一原则源于联合索引的有序组织方式。现代数据库也可能通过跳跃扫描等优化利用非前导列，实际效果需要结合执行计划判断。

#### Q7. 如何设计联合索引的字段顺序？

主要根据查询条件、排序要求和索引复用需求设计。

通常将频繁使用的等值过滤字段放在前面，再根据实际查询需求组织范围查询字段和排序字段。

同时需要考虑其他查询能否复用索引的前导字段，以及字段的数据分布和过滤能力。

例如多租户系统经常根据 tenant_id、agent_id 查询运行记录，并按照 created_at 排序，可以建立 `(tenant_id, agent_id, created_at)` 联合索引。

最终通过 EXPLAIN ANALYZE 验证索引效果。

#### Q8. 什么是覆盖索引？与索引条件下推有什么区别？

覆盖索引是指查询所需要的数据全部包含在索引中，可以尽可能直接从索引返回结果，避免额外访问完整数据行。

索引条件下推则是将能够利用索引字段判断的过滤条件提前到索引扫描阶段执行，只对满足条件的记录进行后续数据访问。

两者的核心区别是覆盖索引主要用于消除回表，索引条件下推主要用于减少回表次数。

#### Q9. 哪些情况下索引可能无法有效使用？

主要包括以下几类情况：

- 对索引字段进行函数计算或不合适的类型转换。
- 使用前导通配符进行模糊匹配。
- 查询条件与联合索引的字段组织顺序不匹配。
- 查询匹配数据比例过高，优化器认为全表扫描成本更低。
- 数据统计信息不准确，导致优化器选择不合适的执行计划。

可以通过查询改写、表达式索引、联合索引调整和更新统计信息等方式进行优化，并通过执行计划验证。

#### Q10. 为什么建立了索引，数据库仍然选择全表扫描？

数据库查询优化器采用基于成本的执行计划选择机制。

如果查询需要返回整张表中的大部分数据，通过索引定位后再访问数据表可能产生大量随机页面访问，其成本可能高于顺序扫描。

此外，表数据量较小、索引过滤能力较弱或统计信息不准确，也可能导致数据库选择全表扫描。

因此索引存在只代表数据库拥有一种访问路径，具体执行方式由优化器根据估计成本决定。

#### Q11. PostgreSQL 有哪些索引类型？如何选择？

PostgreSQL 支持 B-tree、Hash、GIN、GiST、SP-GiST 和 BRIN 等索引类型。

B-tree 适合普通等值、范围和排序查询，是最常用的索引。

Hash 适合等值查询。

GIN 适合 JSONB、数组和全文检索等包含关系查询。

GiST 和 SP-GiST 适合特定空间数据、范围数据和复杂数据结构。

BRIN 适合规模较大且字段值与物理数据分布具有较强相关性的表，例如按照时间追加的日志表。

实际选型主要取决于数据类型和查询操作。

#### Q12. 什么是 GIN 索引？为什么适合 JSONB？

GIN 是一种通用倒排索引结构，通过提取数据中的多个可检索元素，建立元素到对应记录的映射关系。

JSONB 对象可能包含多个 Key、Value 和嵌套结构，GIN 可以将其中可索引的元素分别建立索引，从而加快包含关系、Key 存在性等查询。

这与全文检索中的倒排索引具有相似思想。

其代价是一个数据行可能对应多个索引项，因此写入和索引维护开销可能较高。

#### Q13. EXPLAIN 和 EXPLAIN ANALYZE 有什么区别？

EXPLAIN 用于查看查询优化器生成的执行计划，包括预计扫描方式、执行成本和输出行数。

EXPLAIN ANALYZE 会实际执行 SQL，并记录真实执行时间、实际行数和循环次数等信息。

结合 BUFFERS 参数，还可以分析共享缓冲区命中和数据块读取情况。

实际性能优化中，可以通过比较预计行数与实际行数，分析扫描方式、过滤成本和 I/O 开销，定位查询瓶颈。

#### Q14. PostgreSQL 有哪些常见的扫描方式？

主要包括 Seq Scan、Index Scan、Index Only Scan 和 Bitmap Heap Scan。

Seq Scan 顺序读取表数据，适合小表或查询大量记录的场景。

Index Scan 通过索引定位目标记录，适合选择性较高的查询。

Index Only Scan 尽可能直接从索引返回数据，减少堆表访问。

Bitmap Heap Scan 先收集索引匹配位置，再按照数据块组织访问，适合匹配记录数量较多且分布较为分散的查询。

优化器根据数据规模和访问成本选择扫描方式。

#### Q15. 数据库 JOIN 有哪些底层执行算法？

主要包括 Nested Loop Join、Hash Join 和 Merge Join。

Nested Loop Join 逐行遍历外表，并在内表中查找匹配记录，适合外表较小、内表具有索引的场景。

Hash Join 通过构建哈希表进行匹配，适合较大数据集之间的等值连接。

Merge Join 利用两个有序数据集，通过类似双指针归并的方式进行匹配，适合有序数据连接。

数据库根据数据规模、索引、内存和排序情况选择相应的连接算法。

#### Q16. 什么是深分页？如何优化？

深分页指使用较大的 OFFSET 查询后面页码的数据。

由于数据库通常需要扫描并跳过 OFFSET 对应的记录，因此随着偏移量增加，查询成本可能持续上升。

常见优化方案是使用键集分页，通过上一页最后一条记录的排序字段作为下一页查询条件。

例如根据 created_at 和 id 建立联合索引，直接定位到下一页开始的位置。

这种方式能够减少无效扫描，使历史记录、日志和信息流等连续分页查询具有更加稳定的性能。

#### Q17. 如何排查和优化慢 SQL？

我通常从瓶颈定位、执行计划分析、针对性优化和效果验证四个阶段进行处理。

首先，通过慢查询日志或 pg_stat_statements 找到高频、高耗时的 SQL，并排除连接池和锁等待问题。

其次，通过 EXPLAIN ANALYZE 分析扫描方式、实际行数、索引使用、JOIN 执行和数据页访问情况。

然后根据瓶颈选择查询改写、联合索引、覆盖索引、减少返回字段、分页优化或更新统计信息等方案。

最后通过对照测试比较执行时间、P95 延迟、数据页访问量和写入开销，验证优化效果。

#### Q18. 为什么不能给数据库的每个字段都建立索引？

因为索引本质上是通过空间和写入成本换取读取性能。

索引过多会增加存储空间占用，并导致插入、删除和更新数据时需要维护更多索引结构，从而增加写入开销。

此外，冗余索引还可能增加缓存压力和数据库维护成本。

因此索引应该根据真实查询需求设计，优先覆盖高频过滤、关联、排序和唯一性约束等场景，并定期检查索引使用情况。

### 第四部分：本阶段重点总结

#### 一、知识掌握优先级

| 知识点 | 重要程度 | 掌握要求 |
|--------|--------|--------|
| B+ 树原理 | ★★★★★ | 理解为什么适合数据库 |
| 聚簇索引与非聚簇索引 | ★★★★★ | 掌握 PG 与 MySQL 区别 |
| 回表与覆盖索引 | ★★★★★ | 熟练面试回答 |
| 联合索引与最左前缀 | ★★★★★ | 能独立设计索引 |
| 索引失效与成本选择 | ★★★★★ | 理解常见原因 |
| EXPLAIN ANALYZE | ★★★★★ | 能够阅读执行计划 |
| GIN 与 JSONB 索引 | ★★★★★ | Agent 项目重点 |
| 部分索引 | ★★★★★ | 任务调度与软删除 |
| JOIN 底层算法 | ★★★★☆ | 理解三种算法 |
| 深分页优化 | ★★★★★ | 熟练编写 SQL |
| 表达式索引 | ★★★★☆ | 掌握常见用途 |
| 索引条件下推 | ★★★★☆ | MySQL 面试重点 |
| BRIN、GiST | ★★★☆☆ | 理解适用场景 |
| 慢 SQL 排查 | ★★★★★ | 建立完整分析思路 |

#### 二、PostgreSQL 与 MySQL 核心对照

| 知识点 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 常用索引结构 | B-tree | B+ 树类结构 |
| 表数据组织 | Heap Table | 聚簇索引 |
| 普通索引定位 | TID | 主键值 |
| 覆盖查询 | Index Only Scan | Using index |
| 附加索引字段 | INCLUDE | 通常通过联合索引实现 |
| 部分索引 | 原生支持 | 无直接对应机制 |
| JSON 索引 | GIN、表达式索引 | 生成列、函数索引等 |
| 模糊查询优化 | pg_trgm | 全文索引等 |
| 查询计划 | EXPLAIN ANALYZE | EXPLAIN ANALYZE |
| JOIN 算法 | Nested Loop、Hash、Merge | Nested Loop、Hash 等 |
| 统计维护 | ANALYZE | ANALYZE TABLE |

#### 三、本阶段知识体系

```mermaid
flowchart TD
    n1["数据库索引与查询优化"]
    n2["索引原理"]
    n1 --> n2
    n3["磁盘I/O与数据页"]
    n2 --> n3
    n4["B树与B+树"]
    n2 --> n4
    n5["索引的读写成本"]
    n2 --> n5
    n6["数据组织"]
    n1 --> n6
    n7["PostgreSQL堆表"]
    n6 --> n7
    n8["InnoDB聚簇索引"]
    n6 --> n8
    n9["二级索引"]
    n6 --> n9
    n10["回表"]
    n6 --> n10
    n11["覆盖索引"]
    n6 --> n11
    n12["索引设计"]
    n1 --> n12
    n13["单列索引"]
    n12 --> n13
    n14["联合索引"]
    n12 --> n14
    n15["最左前缀原则"]
    n12 --> n15
    n16["GIN倒排索引"]
    n12 --> n16
    n17["部分索引"]
    n12 --> n17
    n18["表达式索引"]
    n12 --> n18
    n19["查询执行"]
    n1 --> n19
    n20["查询优化器"]
    n19 --> n20
    n21["Seq Scan"]
    n19 --> n21
    n22["Index Scan"]
    n19 --> n22
    n23["Index Only Scan"]
    n19 --> n23
    n24["Bitmap Heap Scan"]
    n19 --> n24
    n25["三种JOIN算法"]
    n19 --> n25
    n26["性能优化"]
    n1 --> n26
    n27["索引无法有效使用"]
    n26 --> n27
    n28["EXPLAIN ANALYZE"]
    n26 --> n28
    n29["深分页"]
    n26 --> n29
    n30["慢SQL排查"]
    n26 --> n30
    n31["Agent项目索引设计"]
    n26 --> n31
```

至此，第三阶段完成。

**第四阶段：事务、锁与 MVCC。**

这是数据库课程中原理最重要的阶段，与第三阶段具有同等的面试价值。

接下来重点学习 ACID、脏读、不可重复读、幻读、事务隔离级别、PostgreSQL 元组版本、MySQL Undo Log 与 Read View、行锁、间隙锁、Next-Key Lock、死锁、乐观锁、悲观锁以及 `FOR UPDATE SKIP LOCKED`。

这一阶段会将之前学习的 Redis 分布式锁、原子操作、幂等性、Agent 工具调用控制和数据库事务完整串联起来，解决高并发系统中最核心的**数据正确性与一致性问题**。

2026/12/13 20:09:32 · gpt-6-2-thinking

> **已搜索 3 个网站**
>
>
>
> 思考了 56s

## 4. 事务、锁与 MVCC

### 本章结构图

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

```mermaid
flowchart TD
    T["索引值 10 20 30 40"] --> R["记录锁锁定 20 本身"]
    R --> RU["更新 20 被阻塞"]
    T --> G["间隙锁锁定开区间 10 到 20"]
    G --> GI["插入 15 被阻塞 等待"]
    T --> N["Next-Key Lock 锁定 10 到 20 闭区间"]
    N --> NB["既防更新 20 又防插入 15"]
```

这是数据库课程中最核心的原理章节，也是 PostgreSQL 和 MySQL 面试的重点。

上一阶段的索引主要解决**数据访问效率**问题，而这一阶段主要解决**并发访问时的数据正确性**问题。

结合之前学习的 Redis 原子操作、分布式锁和幂等性，本阶段主要掌握：

- 数据库事务与 ACID。
- 脏读、不可重复读、幻读、更新丢失。
- 四种事务隔离级别。
- MVCC 多版本并发控制。
- PostgreSQL 与 MySQL 的 MVCC 实现区别。
- 行锁、表锁、间隙锁、Next-Key Lock。
- 乐观锁、悲观锁与死锁。
- 原子条件更新与并发任务领取。
- Agent 工具调用、任务调度和数据库幂等设计。

### 第一部分：核心知识学习

#### 一、数据库事务（Transaction）

##### 1. 什么是事务？

事务是由一个或多个数据库操作组成的逻辑工作单元，这些操作作为一个整体提交或回滚。

例如 AgentHub 中，用户创建一次评测任务，需要完成三个操作：



1. 创建评测任务记录 2. 扣减用户评测额度 3. 创建待执行任务事件



如果第一个操作成功，第二个操作失败，数据库就可能产生一个没有正常扣减额度的任务。

因此，需要将三个操作放在同一个事务中。

```sql
BEGIN;

INSERT INTO evaluation_runs (id, status)
VALUES (1001, 'pending');

UPDATE users
SET quota = quota - 1
WHERE id = 2001;

INSERT INTO outbox_events (task_id, event_type)
VALUES (1001, 'task.created');

COMMIT;
```

执行流程：



```mermaid
flowchart TD
    n1["BEGIN"]
    n2["创建评测任务"]
    n3["扣减用户额度"]
    n4["创建任务事件"]
    n5["├ 全部成功 COMMIT"]
    n6["└ 出现错误 ROLLBACK"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



这里假设用户额度已经通过可靠的条件更新或约束检查。

##### 2. 事务常用命令

| 命令 | 作用 |
|--------|--------|
| BEGIN | 开启事务 |
| COMMIT | 提交事务 |
| ROLLBACK | 回滚事务 |
| SAVEPOINT | 创建事务保存点 |
| ROLLBACK TO SAVEPOINT | 回滚至指定保存点 |

保存点允许事务进行局部回滚：

```sql
BEGIN;

INSERT INTO agents (id, name)
VALUES (1, 'ResearchAgent');

SAVEPOINT sp1;

INSERT INTO agent_tools (agent_id, tool_id)
VALUES (1, 101);

ROLLBACK TO SAVEPOINT sp1;

COMMIT;
```

最终 Agent 记录被保留，工具关联记录被回滚。

##### 3. 自动提交（Autocommit）

如果没有显式开启事务，PostgreSQL 服务端通常会将单条 SQL 放在一个隐式事务中执行。

```sql
UPDATE users
SET quota = quota + 100
WHERE id = 1;
```

这条 SQL 本身就具有事务保障。

但在 Python 数据库驱动和 SQLAlchemy 中，可能默认自动开启事务，并等待应用显式执行 `commit()`。

因此实际开发时要理解两个层次：



数据库服务端的事务机制

Python驱动 / ORM的事务管理方式



SQLAlchemy 的事务生命周期将在第六阶段详细学习。

#### 二、ACID：数据库事务的四大特性

ACID 是描述数据库事务核心性质的四个概念。

| 特性 | 英文 | 核心含义 |
|--------|--------|--------|
| 原子性 | Atomicity | 事务中的操作作为整体提交或回滚 |
| 一致性 | Consistency | 事务使数据库从一个合法状态转换到另一个合法状态 |
| 隔离性 | Isolation | 并发事务按照规定的隔离语义执行 |
| 持久性 | Durability | 已提交的数据在故障后能够恢复 |

##### 1. 原子性（Atomicity）

例如账户转账：



账户A扣减100元 账户B增加100元



两项操作必须共同成功，或者共同回滚。

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE id = 2;

COMMIT;
```

PostgreSQL 通过事务状态、MVCC 和日志恢复等机制实现事务原子性；MySQL InnoDB 则主要通过 Undo Log 等机制支持事务回滚。

##### 2. 一致性（Consistency）

一致性要求事务执行前后的数据满足数据库约束和业务规则。

例如：



账户余额不能为负数。

同一个任务不能重复创建。

Agent运行记录必须关联有效的Agent。

已完成任务不能被非法修改为待执行。



一致性由多个机制共同保障：



数据库约束 + 事务原子性 + 事务隔离性 + 正确的业务逻辑



##### 3. 隔离性（Isolation）

当多个事务同时操作数据库时，需要控制它们之间的相互影响。



事务A：修改用户额度

事务B：读取用户额度

事务C：扣减用户额度



数据库通过 MVCC、锁和事务隔离级别管理这些并发操作。

隔离级别越严格，允许出现的并发现象通常越少，但也可能增加等待、冲突或事务重试成本。

##### 4. 持久性（Durability）

事务提交后，即使数据库进程崩溃，也应该能够根据持久化机制恢复已经提交的数据。

PostgreSQL 主要依赖 WAL（Write-Ahead Logging，预写日志）。

MySQL InnoDB 主要通过 Redo Log 等机制实现崩溃恢复。

下一阶段将专门讲解 WAL、Redo Log、Undo Log 和 Binlog。

##### ACID 的整体关系



原子性：保证操作作为整体完成

隔离性：保证并发操作符合隔离规则

持久性：保证提交结果能够恢复

一致性：保证数据最终满足约束与业务规则



#### 三、并发事务可能产生哪些问题？

这是理解事务隔离级别和 MVCC 的前提。

##### 1. 脏读（Dirty Read）

一个事务读取到了另一个事务尚未提交的数据。

假设初始余额为 1000：



时间       事务 A                 事务 B ───────────────────────────────────────── T1       BEGIN T2       余额修改为800 T3                              读取余额800 T4       ROLLBACK ─────────────────────────────────────────

最终余额：1000 事务B读取的800从未正式提交。



事务 B 读取了一个后来被回滚的数据，这就是脏读。

##### 2. 不可重复读（Non-repeatable Read）

同一个事务两次读取同一条记录，得到不同的结果。



时间       事务 A                 事务 B ───────────────────────────────────────── T1       BEGIN T2       读取余额1000 T3                              修改余额为800 T4                              COMMIT T5       再次读取余额800 ─────────────────────────────────────────



第一次读取 1000，第二次读取 800。

不可重复读关注的是**同一条记录的内容发生变化**。

##### 3. 幻读（Phantom Read）

同一个事务使用相同的查询条件执行两次查询，发现满足条件的记录集合发生变化。

例如：

```sql
SELECT *
FROM agent_runs
WHERE status = 'pending';
```



时间       事务 A                 事务 B ───────────────────────────────────────── T1       查询待执行任务：10条 T2                              新增待执行任务 T3                              COMMIT T4       再次查询：11条 ─────────────────────────────────────────



幻读关注的是**满足查询条件的数据集合发生变化**。

##### 4. 更新丢失（Lost Update）

两个事务根据同一个旧值进行计算，后提交的更新覆盖前一个更新。

假设 Token 使用量初始为 1000：



时间       事务 A                 事务 B ───────────────────────────────────────── T1       读取1000 T2                              读取1000 T3       计算1000+500 T4                              计算1000+300 T5       写入1500并提交 T6                              写入1300并提交 ─────────────────────────────────────────

最终结果：1300 正确结果：1800



解决方案包括原子更新：

```sql
UPDATE users
SET token_usage = token_usage + 500
WHERE id = 1;
```

也可以使用行锁、乐观锁和更严格的事务隔离机制。

这与 Redis 中 `GET + SET` 和 `INCRBY` 的区别属于同一种并发问题。

##### 5. 写偏斜（Write Skew）

这是理解 MVCC 和 Serializable 隔离级别时非常有价值的进阶知识。

假设系统要求至少有一个模型 Provider 保持启用。



Provider A：启用

Provider B：启用



两个管理员同时执行操作：



事务A：发现B仍然启用，因此关闭A。

事务B：发现A仍然启用，因此关闭B。



两个事务修改的是不同记录，因此不一定产生直接的行锁冲突。

最终：



Provider A：关闭

Provider B：关闭

违反了至少一个Provider启用的业务规则。



写偏斜通常涉及跨记录的业务约束。可以通过锁定相关资源、数据库约束或 Serializable 隔离级别等方式处理。

##### 并发异常总结

| 问题 | 核心表现 |
|--------|--------|
| 脏读 | 读到其他事务未提交的数据 |
| 不可重复读 | 同一记录两次读取的值不同 |
| 幻读 | 相同查询条件对应的记录集合变化 |
| 更新丢失 | 一个事务的更新被另一个事务覆盖 |
| 写偏斜 | 多个事务分别修改不同数据，最终违反共同约束 |

#### 四、事务隔离级别

SQL 标准定义了四种事务隔离级别。

| 隔离级别 | 中文名称 | 脏读 | 不可重复读 | 幻读 |
|--------|--------|--------|--------|--------|
| Read Uncommitted | 读未提交 | 可能 | 可能 | 可能 |
| Read Committed | 读已提交 | 避免 | 可能 | 可能 |
| Repeatable Read | 可重复读 | 避免 | 避免 | 标准允许 |
| Serializable | 可串行化 | 避免 | 避免 | 避免 |

这是 SQL 标准规定的最低隔离要求，具体数据库实现可能提供更严格的保障。

##### 1. Read Uncommitted：读未提交

允许事务读取其他事务尚未提交的数据，隔离程度最低。

PostgreSQL 虽然接受该隔离级别的设置，但实际按照 Read Committed 执行，因此不会产生脏读。

##### 2. Read Committed：读已提交

每条普通查询只能读取查询开始时已经提交的数据，以及当前事务自身的修改。



```mermaid
flowchart TD
    n1["事务A开启"]
    n2["第一次SELECT 快照S1"]
    n3["事务B修改数据并提交"]
    n4["第二次SELECT 快照S2"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



两次查询使用不同的快照，因此可能读取到不同的结果。

**这是 PostgreSQL 的默认事务隔离级别。**

##### 3. Repeatable Read：可重复读

事务中的普通查询使用相对固定的事务快照。



```mermaid
flowchart TD
    n1["事务A"]
    n2["第一次查询 建立快照S1"]
    n3["事务B修改数据并提交"]
    n4["第二次查询 仍使用S1"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



因此事务内可以看到一致的历史数据视图。

PostgreSQL 的 Repeatable Read 基于快照隔离，可以避免脏读、不可重复读和幻读，但仍然可能出现写偏斜等序列化异常。

**MySQL InnoDB 默认使用 Repeatable Read。**

##### 4. Serializable：可串行化

最高的标准事务隔离级别。

其目标是让多个并发事务的执行结果，等价于这些事务按照某种顺序串行执行的结果。



```mermaid
flowchart TD
    n1["实际执行："]
    n2["事务A"]
    n3["事务B"]
    n4["事务C"]
    n5["最终效果等价于："]
    n6["事务A 事务B 事务C"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



PostgreSQL 使用 SSI（Serializable Snapshot Isolation，可串行化快照隔离），在快照隔离基础上检测危险的事务读写依赖关系，必要时中止某个事务，要求应用重新执行。

##### 5. PostgreSQL 与 MySQL 隔离级别对比

| 知识点 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 默认隔离级别 | Read Committed | Repeatable Read |
| Read Uncommitted | 实际等价于 RC | 支持 |
| RC 普通查询 | 每条语句建立新快照 | 每次一致性读建立新快照 |
| RR 普通查询 | 事务级快照 | 通常复用首次一致性读快照 |
| RR 幻读处理 | 快照隔离 | 快照读及相应的锁机制 |
| Serializable | SSI | 更严格的锁与隔离机制 |

##### 6. 如何设置隔离级别？

PostgreSQL：

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT *
FROM agent_runs;

COMMIT;
```

查看当前隔离级别：

```sql
SHOW transaction_isolation;
```

对于普通 Web 后端业务，PostgreSQL 默认的 Read Committed 通常已经足够。复杂的并发业务可以结合原子 SQL、行锁或更严格的隔离级别解决。

#### 五、MVCC：多版本并发控制

MVCC（Multi-Version Concurrency Control）是关系型数据库中非常重要的并发控制机制。

##### 1. 为什么需要 MVCC？

假设一个事务正在修改用户余额，另一个事务需要查询余额。

如果完全依靠锁进行并发控制：



```mermaid
flowchart TD
    n1["事务A：获取写锁，修改数据"]
    n2["事务B：等待事务A释放锁"]
    n3["事务A提交"]
    n4["事务B读取数据"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



读写操作相互等待，会降低数据库的并发处理能力。

MVCC 的解决思路是：**为同一条逻辑记录保留多个数据版本，不同事务根据自己的快照读取对应的可见版本。**



```mermaid
flowchart TD
    n1["同一条逻辑记录"]
    n2["版本V1：balance = 1000"]
    n3["版本V2：balance = 800"]
    n4["版本V3：balance = 600"]
    n5["事务A的快照 读取V1"]
    n6["事务B的快照 读取V2"]
    n7["事务C的快照 读取V3"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



这样，普通读取操作就可以与写入操作并发执行。

##### 2. MVCC 的核心组成

```mermaid
flowchart TD
    n1["MVCC"]
    n2["数据版本"]
    n1 --> n2
    n3["保存数据修改前后的不同状态"]
    n2 --> n3
    n4["事务标识"]
    n1 --> n4
    n5["识别创建或修改版本的事务"]
    n4 --> n5
    n6["Snapshot / Read View"]
    n1 --> n6
    n7["描述事务能够看到的数据范围"]
    n6 --> n7
    n8["可见性判断"]
    n1 --> n8
    n9["选择当前事务应该读取的版本"]
    n8 --> n9
    n10["历史版本清理"]
    n1 --> n10
    n11["回收不再被需要的版本"]
    n10 --> n11
```

PostgreSQL 和 MySQL InnoDB 都使用 MVCC，但具体实现方式存在较大区别。

#### 六、PostgreSQL 的 MVCC 实现

##### 1. Tuple：元组版本

PostgreSQL 的一条逻辑记录可以对应多个物理元组版本。

例如初始数据：

```text
id = 1
balance = 1000
```

执行：

```sql
UPDATE accounts
SET balance = 800
WHERE id = 1;
```

PostgreSQL 通常不会直接覆盖原来的元组，而是创建一个新的元组版本。



```mermaid
flowchart TD
    n1["Heap Table"]
    n2["旧版本："]
    n3["┌ ┐"]
    n4["id=1 | balance=1000"]
    n5["└ ┘"]
    n6["新版本："]
    n7["id=1 | balance=800"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



旧版本会继续保留一段时间，供仍然需要读取旧数据的事务使用。

##### 2. xmin 与 xmax

PostgreSQL 的每个元组具有一些系统字段。

| 系统字段 | 作用 |
|--------|--------|
| xmin | 创建该元组版本的事务 ID |
| xmax | 删除、替换该版本或对其加锁的事务相关信息 |
| ctid | 当前物理元组的位置 |

可以直接查询：

```sql
SELECT xmin, xmax, ctid, *
FROM accounts;
```

假设事务 100 创建了一条记录：

```text
版本V1

id      = 1
balance = 1000
xmin    = 100
xmax    = 0
```

事务 200 修改该记录后，可以简化理解为：

```mermaid
flowchart TD
    n1["旧版本 V1"]
    n2["balance = 1000"]
    n1 --> n2
    n3["xmin = 100"]
    n1 --> n3
    n4["xmax = 200"]
    n1 --> n4
    n5["新版本 V2"]
    n6["balance = 800"]
    n5 --> n6
    n7["xmin = 200"]
    n5 --> n7
    n8["xmax = 0"]
    n5 --> n8
```

数据库根据事务提交状态、快照和这些版本信息，判断当前事务应该读取哪个版本。

实际的 xmax 还可能包含行锁相关信息，因此数据库需要结合元组状态进行判断。[[PostgreSQL: Documentation: 18: 5.6. System Columns](https://www.postgresql.org/docs/18/ddl-system-columns.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 18: Appendix M. Glossary](https://www.postgresql.org/docs/18/glossary.html?utm_source=chatgpt.com)]

##### 3. Snapshot：事务快照

快照并不是将整张数据库复制一份。

它记录的是判断数据版本是否可见所需的事务信息，主要包括：

- 快照的事务 ID 边界。
- 快照建立时仍处于运行状态的事务集合。
- 当前事务自身的执行信息。

例如：



```mermaid
flowchart TD
    n1["事务100：已提交"]
    n2["事务101：正在运行"]
    n3["事务102：已提交"]
    n4["事务103：正在运行"]
    n5["建立快照"]
    n6["快照记录活跃事务及事务ID边界"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



读取数据时，数据库判断：



创建该版本的事务是否已经提交？

该事务在快照建立时是否可见？

当前版本是否已经被可见事务删除？

是否属于当前事务自己的修改？



通过这些判断确定应该读取哪个元组版本。

##### 4. RC 与 RR 如何通过 MVCC 实现？

假设初始余额为 1000。



时间         事务A                     事务B ────────────────────────────────────────────── T1         第一次SELECT 读取1000 T2                                   UPDATE为800 T3                                   COMMIT T4         第二次SELECT



在 Read Committed 下：



```mermaid
flowchart TD
    n1["第一次SELECT Snapshot 1 1000"]
    n2["第二次SELECT Snapshot 2 800"]
    n1 --> n2
```



在 Repeatable Read 下：



```mermaid
flowchart TD
    n1["第一次SELECT Snapshot 1 1000"]
    n2["第二次SELECT Snapshot 1 1000"]
    n1 --> n2
```



两者最核心的区别就是普通查询使用快照的时机：

| 隔离级别 | 快照机制 |
|--------|--------|
| Read Committed | 每条语句使用新的快照 |
| Repeatable Read | 复用事务首次非事务控制语句建立的快照 |
| Serializable | 事务级快照，并检测序列化冲突 |

[[PostgreSQL: Documentation: 18: 13.2. Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html?utm_source=chatgpt.com)]

##### 5. 历史版本如何清理？

随着数据不断更新，PostgreSQL 中可能积累大量历史版本。

```text
V1 → V2 → V3 → V4 → V5
```

当某个旧版本不再被任何相关事务需要时，就可以进行清理。

PostgreSQL 主要通过 VACUUM 回收这些已经失效的元组空间。

```mermaid
flowchart TD
    n1["数据更新"]
    n2["产生新旧版本"]
    n3["旧版本不再被事务需要"]
    n4["VACUUM清理"]
    n5["空间可以重新使用"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

如果一个事务长时间不结束，可能导致部分历史版本无法及时回收，进而造成表膨胀。

这也是 PostgreSQL 实际开发中需要避免长事务的重要原因。

#### 七、MySQL InnoDB 的 MVCC 实现

MySQL InnoDB 与 PostgreSQL 的主要区别在于历史版本的存储位置。

##### 1. Undo Log

InnoDB 的聚簇索引记录保存当前版本，历史版本可以通过 Undo Log 中的信息重建。

| balance = 600 |
|---|
| DB_TRX_ID = 300 |
|  |


InnoDB 记录中的重要隐藏字段：

| 字段 | 作用 |
|--------|--------|
| DB_TRX_ID | 最近修改该记录的事务 ID |
| DB_ROLL_PTR | 指向 Undo Log 记录 |
| DB_ROW_ID | 必要时生成的内部行标识 |

如果当前版本对于某个事务不可见，就可以沿着 Undo 版本链重建更早的数据状态。[[MySQL :: MySQL 8.4 Reference Manual :: 17.3 InnoDB Multi-Versioning](https://dev.mysql.com/doc/refman/8.4/en/innodb-multi-versioning.html?utm_source=chatgpt.com)]

##### 2. Read View

Read View 是 InnoDB 用于一致性读的可见性判断结构。

常见源码和面试资料中涉及以下字段：

| 字段 | 含义 |
|--------|--------|
| m_ids | 创建视图时活跃的读写事务 ID 集合 |
| m_creator_trx_id | 创建 Read View 的事务 ID |
| m_up_limit_id | 判断较早事务版本可见性的边界 |
| m_low_limit_id | 判断较新事务版本不可见性的边界 |

简化判断逻辑：



```mermaid
flowchart TD
    n1["当前版本由自己的事务创建？"]
    n2["├ 是 可见"]
    n3["└ 否"]
    n4["根据事务ID边界和活跃事务集合判断"]
    n5["├ 可见 返回当前版本"]
    n6["└ 不可见 沿Undo版本链查找"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



重点理解 Read View 的作用，不需要背诵源码中的全部判断条件。

##### 3. MySQL 的快照读与当前读

这是 MySQL 高频面试知识。

**快照读（Snapshot Read）：** 普通 SELECT，通过 MVCC 读取符合当前 Read View 的数据版本。

```sql
SELECT balance
FROM accounts
WHERE id = 1;
```

**当前读（Current Read）：** 读取符合当前锁定操作语义的数据版本，并对相关记录进行加锁。

```sql
SELECT balance
FROM accounts
WHERE id = 1
FOR UPDATE;
```

UPDATE、DELETE 等写操作也需要对相关记录进行加锁和修改。

因此，在 MySQL 的 Repeatable Read 隔离级别下，普通 SELECT 和锁定读可能看到不同的数据状态。

##### 4. PostgreSQL 与 MySQL MVCC 对比

| 对比维度 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 历史版本位置 | 堆表中的旧元组 | Undo Log |
| 更新方式 | 通常生成新元组版本 | 更新记录并保存 Undo 信息 |
| 版本标识 | xmin、xmax 等 | DB_TRX_ID 等 |
| 可见性机制 | Snapshot | Read View |
| 历史版本查找 | 根据元组版本及可见性判断 | 通过 Undo 版本链重建 |
| 历史版本清理 | VACUUM | Purge |
| 默认隔离级别 | RC | RR |
| 常见维护问题 | 死元组、表膨胀 | Undo 历史版本积累 |

**两者的核心思想完全相同：保留多个数据版本，通过事务快照控制版本可见性，从而减少普通读写操作之间的阻塞。**

#### 八、数据库锁

MVCC 主要优化读取与写入之间的并发关系，而多个事务同时修改相同资源时，数据库仍然需要使用锁进行协调。

##### 1. 共享锁与排他锁

共享锁（Shared Lock，S Lock）允许多个事务共同持有，通常用于保护需要读取且保持稳定的数据。

排他锁（Exclusive Lock，X Lock）用于排他性修改，阻止其他事务获取不兼容的锁。

简化兼容关系：

| 已持有锁 \\ 请求锁 | 共享锁 | 排他锁 |
|--------|--------|--------|
| 共享锁 | 兼容 | 冲突 |
| 排他锁 | 冲突 | 冲突 |

普通 MVCC 查询通常不需要获取这种行级共享锁，所以可以读取正在被其他事务修改的记录的可见历史版本。

##### 2. 表锁与行锁

| 锁粒度 | 特点 |
|--------|--------|
| 表锁 | 控制整张表的某类操作 |
| 行锁 | 控制特定数据行上的冲突操作 |
| 页锁 | 某些数据库或内部机制使用的数据页级锁 |

行锁的粒度更小，可以使不同事务同时修改不同记录。



```mermaid
flowchart TD
    n1["Agent运行记录"]
    n2["Row 1 Worker A 持有行锁"]
    n3["Row 2 Worker B 持有行锁"]
    n4["Row 3 Worker C 持有行锁"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



三个 Worker 可以并行修改不同记录。

##### 3. PostgreSQL 的行级锁

PostgreSQL 支持四种显式行级锁定模式。

| SQL | 核心作用 |
|--------|--------|
| FOR UPDATE | 排他性锁定记录 |
| FOR NO KEY UPDATE | 较弱的更新锁 |
| FOR SHARE | 共享锁定记录 |
| FOR KEY SHARE | 保护键值及引用关系 |

现阶段最重要的是 `FOR UPDATE`。

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 1
FOR UPDATE;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

COMMIT;
```

执行过程中，其他事务如果尝试获取同一记录上的不兼容锁，就需要等待当前事务结束。

PostgreSQL 的普通 SELECT 仍然可以通过 MVCC 读取相应的可见版本。[[PostgreSQL: Documentation: 17: 13.3. Explicit Locking](https://www.postgresql.org/docs/17/explicit-locking.html?utm_source=chatgpt.com)]

##### 4. PostgreSQL 的表级锁

PostgreSQL 会根据 SQL 操作自动获取相应的表级锁。

例如：

| SQL 操作 | 常见表级锁 |
|--------|--------|
| SELECT | ACCESS SHARE |
| SELECT FOR UPDATE | ROW SHARE |
| INSERT / UPDATE / DELETE | ROW EXCLUSIVE |
| TRUNCATE | ACCESS EXCLUSIVE |
| DROP TABLE | ACCESS EXCLUSIVE |

表级锁并不意味着整张表上的所有其他操作都会被阻塞，不同锁模式具有不同的兼容关系。

例如普通 SELECT 与 UPDATE 可以同时进行，而 ACCESS EXCLUSIVE 会阻塞普通读取。

因此大型数据库迁移需要考虑 DDL 操作获取表锁所造成的影响。

#### 九、MySQL 的记录锁、间隙锁与 Next-Key Lock

这部分属于 MySQL 面试的重点补充。

##### 1. Record Lock：记录锁

Record Lock 锁定的是索引中的具体记录。

假设索引中存在：

```text
10    20    30    40
      🔒
```

锁定 20 对应的索引记录，可以阻止其他事务对该记录进行冲突修改。

InnoDB 的行级锁本质上与索引记录密切相关。

##### 2. Gap Lock：间隙锁

间隙锁用于锁定两个索引记录之间的区间，主要用于阻止其他事务向该区间插入新记录。

```text
10          20          30
  └──────────┘

锁定间隙：(10, 20)
```

此时其他事务尝试插入 15，可能需要等待。

Gap Lock 的主要目标是限制区间内的新数据插入。

##### 3. Next-Key Lock：临键锁

Next-Key Lock 是记录锁和该记录前方间隙锁的组合。

```text
10           20           30
  └───────────┘

Next-Key Lock：(10, 20]
```

它同时保护：



记录20

以及10与20之间的间隙



这样既可以控制现有记录的修改，也可以防止其他事务在被保护的索引范围内插入新数据。

##### 4. MySQL 如何解决幻读？

在 InnoDB 的 Repeatable Read 隔离级别下，需要区分两种情况：

- 普通快照读：通过 MVCC 和相对固定的 Read View 保持查询视图一致。
- 锁定范围查询：通过 Gap Lock 和 Next-Key Lock 等机制限制范围内的并发插入。

例如：

```sql
SELECT *
FROM accounts
WHERE id BETWEEN 10 AND 20
FOR UPDATE;
```

具体锁定范围与索引结构、扫描路径和查询条件有关。

对于通过唯一索引精确定位已经存在的一条记录的情况，通常只需要记录锁，不需要额外锁定间隙。[[MySQL :: MySQL 8.4 Reference Manual :: 17.7.1 InnoDB Locking](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html?utm_source=chatgpt.com); [MySQL :: MySQL 8.4 Reference Manual :: 17.7.1 InnoDB Locking](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html?ff=nopfpls&utm_source=chatgpt.com)]

##### 5. PostgreSQL 为什么不采用相同的间隙锁机制？

PostgreSQL 的 Repeatable Read 通过事务快照避免普通查询中的幻读。

Serializable 则通过 SSI 和谓词锁相关机制跟踪事务的读写依赖关系，在检测到可能产生序列化异常的执行过程时中止事务。

PostgreSQL 中用于 SSI 的谓词锁主要用于冲突检测，而不是像 InnoDB 的间隙锁一样直接阻止区间内的插入。

两种数据库采用了不同的并发控制策略。

#### 十、乐观锁与悲观锁

乐观锁和悲观锁属于两种并发控制思想。

##### 1. 悲观锁（Pessimistic Lock）

悲观锁假设并发冲突可能经常发生，因此在操作之前先锁定资源。

```mermaid
flowchart TD
    n1["获取锁"]
    n2["读取数据"]
    n3["判断业务条件"]
    n4["修改数据"]
    n5["提交事务并释放锁"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

典型实现：

```sql
BEGIN;

SELECT quota
FROM users
WHERE id = 1001
FOR UPDATE;

UPDATE users
SET quota = quota - 1
WHERE id = 1001
  AND quota >= 1;

COMMIT;
```

适合并发冲突较多，或者需要读取数据后完成多个相关数据库操作的场景。

##### 2. 乐观锁（Optimistic Lock）

乐观锁假设并发冲突相对较少，因此读取时不提前锁定资源，而是在更新时检查数据是否发生变化。

常用版本号实现：

```sql
SELECT id, name, version
FROM agents
WHERE id = 1001;
```

假设读取到 version=5。

更新时：

```sql
UPDATE agents
SET name = 'ResearchAgent V2',
    version = version + 1
WHERE id = 1001
  AND version = 5
RETURNING version;
```

如果更新成功，版本变为 6。

如果其他请求已经修改记录，条件就无法匹配，应用需要提示冲突或者重新读取数据。

##### 3. CAS：Compare And Swap

CAS 是比较并交换的思想。



```mermaid
flowchart TD
    n1["Expected Value：期望旧值"]
    n2["New Value：准备写入的新值"]
    n3["实际值等于期望值 更新"]
    n4["实际值不等于期望值 放弃或重试"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



数据库中的版本号条件更新与 CAS 思想非常相似。

Redis 中的 WATCH、Java 中的原子变量以及 PostgreSQL 中的条件 UPDATE，都可以用于实现类似的乐观并发控制。

##### 4. 乐观锁与悲观锁的选型

| 对比维度 | 乐观锁 | 悲观锁 |
|--------|--------|--------|
| 基本思想 | 提交时检测冲突 | 操作前控制冲突 |
| 典型实现 | Version + 条件 UPDATE | SELECT FOR UPDATE |
| 冲突处理 | 更新失败、重试 | 等待锁释放 |
| 适用场景 | 并发冲突较少 | 冲突较多或复杂事务 |
| Agent 应用 | 配置编辑、状态转换 | 多步骤资源分配 |

需要注意，乐观锁的最终 UPDATE 仍然会使用数据库内部的写入锁机制。乐观锁指的是应用层的冲突检测策略。

#### 十一、死锁（Deadlock）

##### 1. 什么是死锁？

死锁指多个事务分别持有其他事务需要的资源，并且相互等待，导致所有相关事务都无法继续执行。



```mermaid
flowchart TD
    n1["事务A持有资源1"]
    n2["└ 等待资源2"]
    n3["事务B持有资源2"]
    n4["└ 等待资源1"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



例如：



时间       事务A                  事务B ──────────────────────────────────────── T1       锁定账户1 T2                             锁定账户2 T3       请求锁定账户2 T4                             请求锁定账户1 ────────────────────────────────────────

事务A等待事务B 事务B等待事务A

形成循环等待



##### 2. 死锁产生的四个必要条件

这与操作系统中的死锁知识相同。

| 条件 | 含义 |
|--------|--------|
| 互斥 | 资源不能同时被不兼容操作持有 |
| 请求与保持 | 持有资源时继续请求其他资源 |
| 不可剥夺 | 资源不能被任意强制转移 |
| 循环等待 | 多个执行者形成环形等待关系 |

##### 3. PostgreSQL 如何处理死锁？

PostgreSQL 会自动检测死锁，并选择中止其中一个事务，使其他事务能够继续执行。

应用程序可能收到 SQLSTATE：

```text
40P01：deadlock_detected
```

此时需要回滚失败事务，并根据业务情况重新执行整个事务。

##### 4. 如何减少死锁？

最有效的方式之一是统一资源访问顺序。



事务A：先锁账户1，再锁账户2

事务B：也先锁账户1，再锁账户2



这样事务 B 可能等待事务 A，但通常不会形成上述循环等待。

其他常用措施包括：

- 缩短事务持续时间。
- 避免事务中执行耗时的网络请求。
- 使用合适的索引减少扫描和锁竞争。
- 将大型事务合理拆分。
- 对可重试事务采用有限次数的退避重试。

#### 十二、锁等待与长事务排查

这是实际后端开发中非常重要的一部分。

##### 1. 如何查看正在运行的事务？

```sql
SELECT
    pid,
    state,
    xact_start,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

重点观察：

| 字段 | 含义 |
|--------|--------|
| pid | 数据库后端进程 ID |
| state | 当前连接状态 |
| xact_start | 当前事务开始时间 |
| wait_event_type | 等待事件类别 |
| wait_event | 具体等待事件 |

##### 2. 如何找到阻塞者？

PostgreSQL 提供 `pg_blocking_pids()`：

```sql
SELECT
    pid,
    pg_blocking_pids(pid) AS blocked_by,
    query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
```

通过它可以找到正在等待锁的事务及其阻塞进程。

##### 3. 常用超时配置

| 参数 | 作用 |
|--------|--------|
| statement_timeout | 限制 SQL 执行时间 |
| lock_timeout | 限制获取锁的等待时间 |
| idle_in_transaction_session_timeout | 限制事务开启后长时间空闲 |

例如在一个事务中：

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '5s';

UPDATE agent_runs
SET status = 'cancelled'
WHERE id = :run_id;

COMMIT;
```

这些配置可以防止请求无限等待，并帮助应用及时进行错误处理。

##### 4. 为什么 Agent 项目特别需要避免长事务？

不合理的方式：

```python
with db.transaction():

    task = db.get_task_for_update(task_id)

    # 调用LLM，可能需要等待60秒
    result = call_llm(task.prompt)

    db.save_result(task_id, result)
```

这种设计可能导致数据库连接和行锁被长时间占用，同时影响历史元组清理。

更合理的方式是：



```mermaid
flowchart TD
    n1["短事务1：领取任务并提交"]
    n2["调用LLM和工具"]
    n3["不持有数据库事务"]
    n4["短事务2：校验执行资格"]
    n5["保存结果并提交"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



**数据库事务应该围绕数据操作设计，而不是覆盖整个 Agent 执行生命周期。**

#### 十三、原子 SQL：数据库并发控制的实用方案

很多实际开发中的并发问题，可以直接通过一条 SQL 解决。

##### 1. 原子计数

```sql
UPDATE users
SET token_usage = token_usage + 100
WHERE id = 1001;
```

数据库会对冲突写入进行协调，避免两个请求读取相同旧值后分别覆盖。

##### 2. 原子额度扣减

```sql
UPDATE users
SET quota = quota - 100
WHERE id = 1001
  AND quota >= 100
RETURNING quota;
```

执行结果：



```mermaid
flowchart TD
    n1["额度充足 扣减成功并返回剩余额度"]
    n2["额度不足 不修改数据，返回空结果"]
    n1 --> n2
```



这与 Redis 使用 Lua 完成判断和额度扣减具有相似的效果。

##### 3. 原子状态转换

```sql
UPDATE agent_runs
SET status = 'running',
    worker_id = :worker_id
WHERE id = :run_id
  AND status = 'pending'
RETURNING id;
```

在 PostgreSQL 默认的 Read Committed 下，多个 Worker 竞争同一任务时，后执行的事务会等待冲突更新完成，并重新检查更新条件。

因此只能有一个 Worker 成功完成该次 pending 到 running 的状态转换。

##### 4. 原子插入与幂等登记

```sql
INSERT INTO tool_actions (
    tenant_id,
    logical_action_id,
    status
)
VALUES (
    :tenant_id,
    :action_id,
    'pending'
)
ON CONFLICT (tenant_id, logical_action_id)
DO NOTHING
RETURNING id;
```

通过数据库唯一约束解决并发插入竞争。

##### 5. 常见并发控制方案归纳

| 业务需求 | 推荐方式 |
|--------|--------|
| 计数器增加 | UPDATE SET value = value + n |
| 防止额度不足 | 条件 UPDATE |
| 防止重复创建 | UNIQUE + ON CONFLICT |
| 防止配置覆盖 | Version + 条件 UPDATE |
| 复杂多步骤操作 | 事务 + FOR UPDATE |
| 跨记录一致性 | 合适的锁或 Serializable |
| 长时间异步任务 | 执行租约 + Fencing Token |

对于同一个数据库内部的业务操作，优先考虑数据库提供的原子操作和事务能力。

#### 十四、FOR UPDATE SKIP LOCKED：并发任务领取

这是 PostgreSQL 与 AI Agent 项目结合最有价值的语法之一。

##### 1. 普通 FOR UPDATE 的问题

假设数据库中有三个待执行任务。

```text
Task 001
Task 002
Task 003
```

Worker A 锁定 Task 001 后，Worker B 也尝试获取第一个任务。



```mermaid
flowchart TD
    n1["Worker A Task 001 执行"]
    n2["Worker B Task 001 等待"]
    n3["Task 002、Task 003仍然空闲"]
    n1 --> n2
    n2 --> n3
```



这可能降低任务领取效率。

##### 2. SKIP LOCKED

使用 `SKIP LOCKED` 可以让 Worker 跳过已经被其他事务锁定的记录。

```sql
SELECT id
FROM agent_runs
WHERE status = 'pending'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

执行效果：



```mermaid
flowchart TD
    n1["任务队列"]
    n2["Task 001 Worker A 已锁定"]
    n3["Task 002 Worker B 跳过001，领取002"]
    n4["Task 003 Worker C 跳过前两项，领取003"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



这样多个 Worker 就可以并发领取不同任务。

##### 3. 完整的原子任务领取 SQL

```sql
WITH next_task AS (
    SELECT id
    FROM agent_runs
    WHERE status = 'pending'
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)

UPDATE agent_runs AS r
SET status = 'running',
    worker_id = :worker_id,
    started_at = NOW()
FROM next_task
WHERE r.id = next_task.id
RETURNING r.*;
```

这条 SQL 将查找任务、锁定任务和更新任务状态组合在一起。

##### 4. NOWAIT 与 SKIP LOCKED

| 方式 | 遇到冲突行锁时 |
|--------|--------|
| FOR UPDATE | 等待 |
| FOR UPDATE NOWAIT | 立即报错 |
| FOR UPDATE SKIP LOCKED | 跳过被锁定的记录 |

SKIP LOCKED 特别适合任务队列式消费，但可能跳过暂时被锁定的任务，因此不保证严格的全局 FIFO 顺序。[[PostgreSQL: Documentation: 18: SELECT](https://www.postgresql.org/docs/current/sql-select.html?utm_source=chatgpt.com)]

##### 5. 结合上一阶段的索引

```sql
CREATE INDEX idx_pending_runs
ON agent_runs(created_at, id)
WHERE status = 'pending';
```

完整设计：

```text
部分索引
    └── 快速定位待执行任务

FOR UPDATE SKIP LOCKED
    └── 多Worker并发领取

UPDATE RETURNING
    └── 原子更新并返回任务

短事务提交
    └── 释放数据库锁

Worker执行
    └── 独立运行Agent
```

对于任务规模不大的系统，PostgreSQL 本身就可以实现可靠的任务领取机制，再根据吞吐量和调度需求决定是否引入 Redis 或其他消息中间件。

### 第二部分：结合自己的 AI Agent 项目

#### 十五、AgentHub 的执行租约与 Fencing Token

之前 Redis 阶段已经学习过执行租约和 Fencing Token，现在使用数据库实现这套机制。

##### 1. 为什么仅有 running 状态还不够？



```mermaid
flowchart TD
    n1["Worker A 领取任务"]
    n2["任务状态：running"]
    n3["× Worker A宕机"]
    n1 --> n2
    n2 --> n3
```



如果系统只保存 running 状态，就可能无法判断任务究竟还在执行，还是已经发生故障。

因此需要增加：

| 字段 | 作用 |
|--------|--------|
| worker_id | 当前执行者 |
| lease_until | 执行租约到期时间 |
| lease_fence | 单调递增的执行资格版本 |
| attempt_count | 执行尝试次数 |

##### 2. 原子领取与故障恢复

```sql
WITH candidate AS (
    SELECT id
    FROM agent_runs
    WHERE status = 'pending'
       OR (
           status = 'running'
           AND lease_until <= NOW()
       )
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)

UPDATE agent_runs AS r
SET status = 'running',
    worker_id = :worker_id,
    lease_until = NOW() + INTERVAL '60 seconds',
    lease_fence = lease_fence + 1,
    attempt_count = attempt_count + 1
FROM candidate
WHERE r.id = candidate.id
RETURNING r.id, r.lease_fence;
```

Worker 获得任务 ID 和本次执行资格对应的 fence。

##### 3. 任务执行期间续期

```sql
UPDATE agent_runs
SET lease_until = NOW() + INTERVAL '60 seconds'
WHERE id = :run_id
  AND worker_id = :worker_id
  AND lease_fence = :fence
  AND status = 'running'
  AND lease_until > NOW()
RETURNING id;
```

如果没有更新任何记录，说明当前 Worker 已经无法继续维持原有执行资格。

##### 4. 提交最终结果

```sql
UPDATE agent_runs
SET status = 'succeeded',
    finished_at = NOW()
WHERE id = :run_id
  AND worker_id = :worker_id
  AND lease_fence = :fence
  AND status = 'running'
  AND lease_until > NOW()
RETURNING id;
```

执行过程：

```mermaid
flowchart TD
    n1["Worker A 领取任务"]
    n2["fence = 101"]
    n3["× 发生故障，租约到期"]
    n4["Worker B 重新领取"]
    n5["fence = 102"]
    n6["Worker B 执行成功"]
    n7["Worker A 恢复并尝试提交"]
    n8["数据库检查 fence = 101"]
    n9["拒绝旧执行者的写入"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```

这与 AgentHub 评测体系中的可信执行绑定、`lease_fence` 和执行证据控制直接相关。

如果任务还会写入独立的评测结果表，应当在同一事务中验证执行资格并保存结果；如果涉及外部工具副作用，还需要下游幂等或资源端的执行资格校验。

#### 十六、Agent 工具调用的事务边界

假设 Agent 需要调用外部服务创建工单。



```mermaid
flowchart TD
    n1["数据库事务"]
    n2["调用外部工单API"]
    n3["保存调用结果"]
    n4["提交事务"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



问题在于数据库事务只能控制数据库内部操作。

如果外部工单已经创建成功，但数据库提交失败，数据库回滚不会自动删除外部工单。

因此更合理的架构是：

```text
事务1
├── 创建逻辑工具调用记录
├── 保存幂等键
└── 提交待执行事件

         ↓

Worker
├── 调用外部API
└── 核验真实业务结果

         ↓

事务2
├── 保存工具执行结果
├── 保存核验证据
├── 更新执行状态
└── 提交事务
```

需要处理的业务状态：

| 状态 | 含义 |
|--------|--------|
| PENDING | 尚未开始执行 |
| RUNNING | 正在执行 |
| SUCCEEDED | 已确认执行成功 |
| FAILED | 已确认执行失败 |
| UNKNOWN | 外部执行结果不明确 |

对于 UNKNOWN 状态，可以查询外部业务记录、使用原有幂等键安全重试，或者进入补偿流程。

这就是数据库事务、消息队列、幂等性和 Agent 执行核验相互配合的原因。

#### 十七、PostgreSQL 行锁与 Redis 分布式锁如何选择？

经过 Redis 和 PostgreSQL 两门课程的学习，现在可以系统理解两者的定位。

| 对比维度 | PostgreSQL 行锁 | Redis 分布式锁 |
|--------|--------|--------|
| 保护对象 | 数据库记录及相关操作 | 跨进程共享资源 |
| 生命周期 | 通常随事务结束 | TTL、主动释放 |
| 一致性 | 与数据库事务直接结合 | 需要与业务资源协调 |
| 典型用途 | 额度扣减、业务状态修改 | 缓存重建、计算任务协调 |
| 长时间执行 | 不适合长期持有事务 | 可以结合租约和续期 |
| 持有者失效处理 | 数据库事务结束释放 | TTL、租约机制 |

实际选型可以按照以下思路：

```text
简单计数或条件更新？
    └── 原子UPDATE

防止重复创建业务记录？
    └── UNIQUE + ON CONFLICT

防止并发编辑覆盖？
    └── 乐观锁

多个数据库操作需要共同完成？
    └── 事务 + 必要的行锁

多个Worker领取任务？
    └── FOR UPDATE SKIP LOCKED

长时间运行Agent任务？
    └── Lease + Fencing Token

多个实例竞争缓存重建？
    └── Redis分布式锁
```

掌握这种选型能力，比单纯记住锁的定义更加重要。

### 第三部分：高频面试题与结构化回答

#### Q1. 什么是数据库事务？ACID 是什么？

数据库事务是由一个或多个数据库操作组成的逻辑工作单元，主要具有 ACID 四种特性。

原子性保证事务中的操作作为整体提交或回滚。

一致性保证事务执行前后的数据满足完整性约束和业务规则。

隔离性控制并发事务之间的相互影响，使其符合相应的隔离级别。

持久性保证已经提交的事务结果能够在故障后恢复。

数据库通过事务状态管理、MVCC、锁、约束及持久化日志等机制共同实现这些特性。

#### Q2. 什么是脏读、不可重复读和幻读？

脏读是指一个事务读取到了另一个事务尚未提交的数据。

不可重复读是指同一个事务多次读取同一条记录时，由于其他事务修改并提交，导致读取结果不同。

幻读是指同一个事务多次执行相同范围查询时，满足条件的记录集合发生变化。

三者分别关注未提交数据的可见性、单条记录的变化以及查询结果集合的变化。

#### Q3. 数据库的事务隔离级别有哪些？

SQL 标准定义了读未提交、读已提交、可重复读和可串行化四种隔离级别。

读未提交允许读取尚未提交的数据；读已提交只允许读取已经提交的数据，但可能发生不可重复读和幻读；可重复读进一步保障事务内的重复读取一致性；可串行化要求并发事务的结果等价于某种串行执行顺序。

具体数据库的实现可能提供比 SQL 标准更严格的保障。

PostgreSQL 默认使用 Read Committed，MySQL InnoDB 默认使用 Repeatable Read。

#### Q4. 什么是 MVCC？为什么需要 MVCC？

MVCC 是多版本并发控制，通过保留数据的多个版本，使不同事务能够根据自己的快照读取对应的可见数据。

其核心组成包括数据版本、事务标识、事务快照、版本可见性判断和历史版本清理机制。

MVCC 的主要作用是减少普通读取操作与写入操作之间的锁竞争，提高数据库并发处理能力，同时支持不同事务隔离级别。

#### Q5. PostgreSQL 如何实现 MVCC？

PostgreSQL 通过堆表中的多个元组版本实现 MVCC。

数据更新时通常会创建新的元组版本，旧版本继续保留，并通过 xmin、xmax 和事务状态等信息描述版本的生命周期。

事务读取数据时，根据当前快照和元组可见性规则选择可以读取的版本。

当旧版本不再被任何相关事务需要时，由 VACUUM 回收相应空间。

#### Q6. MySQL 如何实现 MVCC？

MySQL InnoDB 主要通过隐藏事务字段、Undo Log 和 Read View 实现 MVCC。

记录中的 DB_TRX_ID 标识最近修改记录的事务，DB_ROLL_PTR 用于定位 Undo Log 中的历史信息。

读取数据时，根据 Read View 判断当前版本是否可见。如果不可见，则通过 Undo 版本链重建符合可见性要求的历史版本。

不再被事务需要的历史信息由 Purge 机制逐步清理。

#### Q7. PostgreSQL 与 MySQL 的 MVCC 有什么区别？

两者都通过多版本数据和事务快照实现并发控制，主要区别在于历史版本的存储和管理方式。

PostgreSQL 将不同元组版本保存在堆表中，通过 xmin、xmax 和 Snapshot 进行可见性判断，并通过 VACUUM 清理旧版本。

MySQL InnoDB 通过 Undo Log 保存历史版本信息，使用事务隐藏字段和 Read View 进行可见性判断，并通过 Purge 清理历史信息。

此外，两者默认隔离级别也不同，PostgreSQL 默认 RC，MySQL InnoDB 默认 RR。

#### Q8. Read Committed 与 Repeatable Read 的核心区别是什么？

两者最核心的区别是普通读取操作使用快照的时机。

Read Committed 通常为每次查询建立新的快照，因此同一个事务中的两次查询可能看到其他事务已经提交的不同结果。

Repeatable Read 通常在事务内复用一致的快照，使普通重复查询能够看到相对稳定的数据视图。

PostgreSQL 的 Repeatable Read 可以避免幻读，但仍可能存在写偏斜等序列化异常。

#### Q9. PostgreSQL 与 MySQL 如何解决幻读？

PostgreSQL 的 Repeatable Read 通过事务级快照，使普通查询在事务内保持一致的数据视图，从而避免幻读。

MySQL InnoDB 在 Repeatable Read 下，普通快照读通过 MVCC 保持视图一致，锁定范围查询则可以通过间隙锁和 Next-Key Lock 阻止相关范围内的并发插入。

PostgreSQL 在 Serializable 下还通过 SSI 检测可能产生序列化异常的事务依赖关系，必要时中止并重试事务。

#### Q10. 什么是快照读和当前读？

在 MySQL InnoDB 中，快照读是通过 MVCC 读取符合当前 Read View 的数据版本，典型操作是普通 SELECT。

当前读则读取符合当前锁定语义的数据，并对相关记录进行加锁，典型操作包括 SELECT FOR UPDATE 以及相关写操作。

快照读主要用于提高读取并发能力，当前读主要用于需要基于当前数据状态进行修改或锁定的业务场景。

#### Q11. 什么是记录锁、间隙锁和 Next-Key Lock？

记录锁用于锁定索引中的具体记录，防止其他事务对该记录进行冲突操作。

间隙锁用于保护索引记录之间的区间，主要阻止其他事务在该区间插入新记录。

Next-Key Lock 是记录锁和前方间隙锁的组合，同时保护现有记录与相邻插入范围。

InnoDB 在相应隔离级别下通过这些锁机制实现并发写入控制和范围数据保护。

#### Q12. MVCC 能完全替代数据库锁吗？

MVCC 主要通过多版本数据减少普通读取与写入之间的相互阻塞。

但多个事务同时修改相同记录时，仍然需要锁协调写入操作。

对于跨记录的业务约束、复杂状态转换和资源竞争，还可能需要显式行锁、表锁或者更严格的事务隔离机制。

因此 MVCC 和锁是相互配合的并发控制技术。

#### Q13. 乐观锁和悲观锁有什么区别？

悲观锁假设并发冲突可能频繁发生，因此在操作之前锁定资源，典型实现是 SELECT FOR UPDATE。

乐观锁假设冲突相对较少，读取时不提前锁定资源，而是在更新时通过版本号或旧值条件检查是否发生并发修改。

悲观锁适合冲突较多或者需要多步骤操作的场景，乐观锁适合并发冲突较少、允许失败重试的业务。

#### Q14. 什么是死锁？如何解决？

死锁是指多个事务分别持有其他事务所需的资源，并形成循环等待，导致相关事务无法继续执行。

数据库通常通过死锁检测机制发现循环等待，并选择中止其中一个事务，使其他事务继续执行。

在应用设计中，可以通过统一资源访问顺序、缩短事务时间、优化索引和减少不必要的锁竞争降低死锁概率。

发生死锁后，应回滚失败事务，并根据业务情况进行有限重试。

#### Q15. 什么是长事务？为什么需要避免长事务？

长事务是指持续时间较长、长期占用数据库事务资源的操作。

它可能导致数据库连接和锁资源长期占用，增加其他事务的等待时间。

在 MVCC 数据库中，长事务还可能阻止历史版本及时清理，使 PostgreSQL 出现表膨胀，或者使 MySQL 的 Undo 历史信息不断积累。

对于 Agent 系统，我会将任务领取、外部模型调用和结果保存分离，使用短事务完成数据库状态修改。

#### Q16. 如何防止并发更新丢失？

主要有三种方法。

第一，通过原子 UPDATE 直接在数据库中完成计算和修改，避免应用层读取旧值后覆盖。

第二，通过 SELECT FOR UPDATE 获取行锁，将读取与修改放在同一事务中执行。

第三，通过版本号和条件 UPDATE 实现乐观锁，在提交时检查数据是否已经发生变化。

具体选型取决于业务逻辑复杂度和并发冲突频率。

#### Q17. 如何实现数据库任务的并发领取？

在 PostgreSQL 中，可以通过 FOR UPDATE SKIP LOCKED 实现多个 Worker 的并发任务领取。

首先查询符合条件的待执行任务，并跳过已经被其他事务锁定的记录。

然后在同一个事务中将任务状态原子更新为 running，并记录 Worker 身份。

对于耗时任务，可以进一步增加执行租约与 Fencing Token，支持 Worker 故障后的重新领取，并防止旧执行者覆盖新结果。

#### Q18. PostgreSQL 行锁与 Redis 分布式锁有什么区别？

PostgreSQL 行锁主要用于控制数据库记录的并发访问，可以与数据库事务直接结合，适合核心业务数据的修改。

Redis 分布式锁主要用于跨进程、跨服务器的共享资源协调，例如缓存重建和分布式计算任务。

对于数据库内部能够通过原子 SQL、唯一约束或事务完成的操作，我会优先使用数据库自身的并发控制机制。

对于跨服务资源协调，则可以结合 Redis 锁、执行租约和幂等机制进行设计。

#### Q19. 什么是写偏斜？Serializable 如何解决？

写偏斜指多个事务根据相同或相近的业务状态，分别修改不同的数据记录，最终共同违反某个跨记录业务约束。

由于事务修改的记录不同，普通行级写锁可能无法直接发现冲突。

PostgreSQL 的 Serializable 通过 SSI 检测事务之间可能导致序列化异常的读写依赖，在必要时中止其中一个事务，并要求应用重新执行。

对于涉及跨记录业务约束的操作，也可以根据具体场景通过显式资源锁定或数据库约束实现并发控制。

### 第四部分：本阶段重点总结

#### 一、知识掌握优先级

| 知识点 | 重要程度 | 掌握要求 |
|--------|--------|--------|
| ACID | ★★★★★ | 熟练回答 |
| 脏读、不可重复读、幻读 | ★★★★★ | 理解并发过程 |
| 四种事务隔离级别 | ★★★★★ | 掌握 PG 与 MySQL 差异 |
| MVCC 原理 | ★★★★★ | 能完整解释 |
| PostgreSQL xmin、xmax | ★★★★★ | 理解元组版本 |
| MySQL Undo Log、Read View | ★★★★★ | 掌握基本机制 |
| 快照读与当前读 | ★★★★★ | MySQL 高频考点 |
| 行锁、共享锁、排他锁 | ★★★★★ | 理解冲突关系 |
| 间隙锁、Next-Key Lock | ★★★★☆ | 理解作用 |
| 乐观锁、悲观锁 | ★★★★★ | 熟练选型 |
| 死锁 | ★★★★★ | 掌握原因与解决方法 |
| 原子条件更新 | ★★★★★ | 熟练编写 SQL |
| SKIP LOCKED | ★★★★★ | 项目开发重点 |
| Lease、Fencing Token | ★★★★★ | Agent 项目重点 |
| 写偏斜与 SSI | ★★★★☆ | 理解设计思想 |
| PostgreSQL 全部锁模式 | ★★☆☆☆ | 无需背诵兼容矩阵 |

#### 二、容易混淆的概念

| 概念 A | 概念 B | 核心区别 |
|--------|--------|--------|
| 原子性 | 隔离性 | 整体提交回滚与并发控制 |
| 不可重复读 | 幻读 | 单条记录变化与结果集合变化 |
| MVCC | 锁 | 版本可见性与冲突协调 |
| Snapshot | Read View | PG 与 InnoDB 的版本可见性机制 |
| 快照读 | 当前读 | 历史可见版本与锁定操作 |
| 乐观锁 | 悲观锁 | 更新时检测冲突与提前锁定 |
| Record Lock | Gap Lock | 保护已有记录与插入区间 |
| Gap Lock | Next-Key Lock | 仅间隙与间隙加记录 |
| 锁等待 | 死锁 | 单向等待与循环等待 |
| 事务 | 分布式锁 | 数据库工作单元与跨实例互斥 |
| 数据版本号 | Fencing Token | 数据修改冲突与执行资格控制 |

#### 三、本阶段知识体系

```text
数据库事务与并发控制
│
├── 事务基础
│   ├── BEGIN / COMMIT / ROLLBACK
│   ├── SAVEPOINT
│   └── ACID
│
├── 并发异常
│   ├── 脏读
│   ├── 不可重复读
│   ├── 幻读
│   ├── 更新丢失
│   └── 写偏斜
│
├── 隔离级别
│   ├── Read Uncommitted
│   ├── Read Committed
│   ├── Repeatable Read
│   └── Serializable
│
├── MVCC
│   ├── PostgreSQL
│   │   ├── xmin / xmax
│   │   ├── Tuple版本
│   │   ├── Snapshot
│   │   └── VACUUM
│   │
│   └── MySQL InnoDB
│       ├── Undo Log
│       ├── Read View
│       ├── 历史版本链
│       └── Purge
│
├── 锁机制
│   ├── 表锁与行锁
│   ├── 共享锁与排他锁
│   ├── Record Lock
│   ├── Gap Lock
│   ├── Next-Key Lock
│   ├── 乐观锁与悲观锁
│   └── 死锁
│
└── 项目应用
    ├── 原子UPDATE
    ├── 唯一约束与幂等
    ├── FOR UPDATE SKIP LOCKED
    ├── 任务状态机
    ├── Lease / Fencing Token
    └── 短事务与外部工具执行
```

至此，第四阶段完成。

**第五阶段：数据库存储、日志与高可用。**

下一阶段主要学习 PostgreSQL 的 Heap Page、Shared Buffers、WAL、Checkpoint、VACUUM、Autovacuum、主从复制和数据库恢复，同时补充 MySQL 的 Buffer Pool、Redo Log、Undo Log、Binlog 和两阶段提交。

相比第三、第四阶段，第五阶段可以适当降低学习深度，重点理解数据库如何存储数据、如何保证持久性、为什么需要多种日志，以及数据库发生故障后如何恢复。

2026/12/13 20:14:06 · gpt-6-2-thinking

> **已搜索 3 个网站**
>
>
>
> 思考了 2m 15s

## 5. 存储、日志与高可用

### 本章结构图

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

上一阶段学习了事务、锁和 MVCC，解决的是数据库并发访问时的数据正确性问题。

这一阶段主要解决三个问题：

- 数据库中的数据是如何存储和访问的？
- 数据库为什么需要 WAL、Redo Log、Undo Log 等日志？
- 数据库发生宕机、数据误删除或服务器故障时，如何恢复？

本阶段以 PostgreSQL 为主，同时补充 MySQL InnoDB 的存储与日志机制。

相比前面的索引和事务章节，这一阶段适当降低学习深度，重点掌握原理、技术之间的关系以及高频面试知识，不需要深入数据库内核和专业 DBA 运维。

### 第一部分：核心知识学习

#### 一、数据库的物理存储结构

##### 1. Page：数据页

之前学习索引时提到过，数据库通常以页（Page）为单位管理数据，而不是每次单独从磁盘读取一条记录。

PostgreSQL 默认的数据页大小为 8KB，MySQL InnoDB 默认是 16KB。

```mermaid
flowchart TD
    n1["Database"]
    n2["Table A"]
    n1 --> n2
    n3["Page 0"]
    n2 --> n3
    n4["Tuple 1"]
    n3 --> n4
    n5["Tuple 2"]
    n3 --> n5
    n6["Tuple 3"]
    n3 --> n6
    n7["Page 1"]
    n2 --> n7
    n8["Tuple 4"]
    n7 --> n8
    n9["Tuple 5"]
    n7 --> n9
    n10["Table B"]
    n1 --> n10
```

| 概念 | 含义 |
|--------|--------|
| Page | 数据库管理数据的基本页面单位 |
| Tuple | PostgreSQL 中的一条物理元组记录 |
| Heap | 存放表数据的堆表结构 |
| Index | 辅助定位数据的索引结构 |
| TID | 定位元组的数据块编号和块内条目编号 |

当查询某条记录时，数据库通常需要将对应的数据页加载到内存，再从页中获取目标记录。

##### 2. PostgreSQL 数据页的内部结构

可以将一个数据页简化理解为：

```text
┌─────────────────────────────┐
│ Page Header     页头信息     │
├─────────────────────────────┤
│ Item 1          元组位置     │
│ Item 2          元组位置     │
│ Item 3          元组位置     │
├─────────────────────────────┤
│                             │
│        Free Space           │
│          空闲空间            │
│                             │
├─────────────────────────────┤
│ Tuple 3         实际记录     │
│ Tuple 2         实际记录     │
│ Tuple 1         实际记录     │
└─────────────────────────────┘
```

索引通过 TID 定位数据页及其中的条目，进而找到实际元组。

结合上一阶段的 MVCC，可以理解为什么 PostgreSQL 更新一条记录之后，可能同时存在新旧两个元组版本。

##### 3. TOAST：如何存储大型字段？

Agent 项目经常需要存储较大的数据，例如：

- System Prompt 和模型回答。
- 文档内容与工具返回结果。
- JSONB 配置快照。
- Agent 执行轨迹。

这些数据可能远远超过一个普通数据页能够容纳的大小。

PostgreSQL 使用 TOAST（The Oversized-Attribute Storage Technique）机制，对较大的字段进行压缩或行外存储。

| id |
|---|
| status |
| created_at |


这样可以让主表保持相对紧凑，并在需要时读取大型字段。

这也是为什么实际项目中查询任务列表时，应该尽量避免直接使用 `SELECT *`。如果页面只需要任务 ID、状态和创建时间，就没有必要同时读取完整 Prompt、工具输出和执行日志。

#### 二、Shared Buffers 与 Buffer Pool

##### 1. 数据库为什么需要缓冲区？

虽然关系型数据库主要将数据持久化到磁盘，但如果每次查询都直接访问磁盘，性能会受到严重影响。

因此数据库会在内存中缓存经常访问的数据页。

PostgreSQL 称为 **Shared Buffers（共享缓冲区）**，MySQL InnoDB 称为 **Buffer Pool（缓冲池）**。



```mermaid
flowchart TD
    n1["SQL 查询"]
    n2["数据库共享缓冲区"]
    n3["├ 命中 直接读取内存数据页"]
    n4["└ 未命中"]
    n5["操作系统 Page Cache"]
    n6["磁盘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



这与你之前学习的 Redis 缓存具有相似的设计思想，但两者缓存的对象不同。

| 缓存机制 | 缓存对象 |
|--------|--------|
| Redis | 应用层业务对象、查询结果 |
| Shared Buffers | PostgreSQL 数据页和索引页 |
| Buffer Pool | InnoDB 数据页和索引页 |
| Page Cache | 操作系统管理的文件数据 |

Redis 缓存的是业务计算结果，而数据库缓冲区缓存的是底层数据页面。

##### 2. 什么是脏页（Dirty Page）？

当数据库修改内存中的数据页，但对应磁盘页面尚未更新时，这个内存页就称为脏页。



磁盘数据页：balance = 1000

执行 UPDATE

内存数据页：balance = 800 磁盘数据页：balance = 1000

内存页成为脏页



数据库会在合适的时机将脏页写回磁盘。

这种机制可以避免每次 UPDATE 都立即进行随机磁盘写入，从而提高数据库写入性能。

但此时产生了一个关键问题：

**如果事务已经提交，而脏页还没有写入磁盘，数据库突然宕机，如何保证数据不丢失？**

这就是 WAL 和 Redo Log 存在的重要原因。

#### 三、WAL：PostgreSQL 最核心的日志机制

WAL（Write-Ahead Logging，预写日志）是 PostgreSQL 实现数据持久化、崩溃恢复和数据复制的重要基础。

##### 1. WAL 的基本原理

WAL 的核心规则是：**在修改后的数据页写入持久化存储之前，必须先将对应的日志持久化。**

假设执行：

```sql
UPDATE users
SET quota = quota - 100
WHERE id = 1;
```

数据库内部的过程可以简化为：



```mermaid
flowchart TD
    n1["执行 UPDATE"]
    n2["├ 修改 Shared Buffers 中的数据页"]
    n3["└ 生成 WAL 日志"]
    n4["COMMIT"]
    n5["WAL 持久化"]
    n6["返回提交成功"]
    n7["修改后的数据页"]
    n8["后续由数据库刷入磁盘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



在默认同步提交配置下，数据库只需要保证相关 WAL 已经持久化，就可以确认事务提交，而不需要等待所有修改后的数据页写入磁盘。

##### 2. 为什么先写日志比直接写数据页更快？

数据库中的数据可能分布在不同磁盘位置。



```mermaid
flowchart TD
    n1["修改数据A Page 10"]
    n2["修改数据B Page 500"]
    n3["修改数据C Page 1024"]
    n1 --> n2
    n2 --> n3
```



如果每次事务提交都必须立即写入所有修改的数据页，就可能产生大量分散的 I/O。

WAL 则主要按照顺序追加日志：



```mermaid
flowchart TD
    n1["WAL文件："]
    n2["[修改A][修改B][修改C][COMMIT]"]
    n3["顺序追加"]
    n1 --> n2
    n2 --> n3
```



通过 WAL 可以：

- 将部分随机数据写入转换为顺序日志写入。
- 将多次数据页修改合并后再刷盘。
- 降低事务提交时的 I/O 开销。
- 为数据库崩溃恢复提供依据。

##### 3. 数据库宕机后如何恢复？

假设某个事务已经提交：



WAL 日志：已经持久化 ✓

内存数据页：已经修改 ✓

磁盘数据页：尚未修改 ×



此时数据库突然宕机，内存数据丢失。

数据库重新启动后，可以通过 WAL Replay（日志重放）恢复尚未写入磁盘的数据修改。

```mermaid
flowchart TD
    n1["数据库启动"]
    n2["找到恢复起点"]
    n3["读取并重放WAL"]
    n4["恢复数据页"]
    n5["数据库达到一致状态"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

PostgreSQL 还会结合事务提交状态和 MVCC 可见性机制，使未提交事务产生的记录不会被当作正常提交的数据读取。[[PostgreSQL: Documentation: 17: 28.3. Write-Ahead Logging (WAL)](https://www.postgresql.org/docs/17/wal-intro.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 18: 25.3. Continuous Archiving and Point-in-Time Recovery (PITR)](https://www.postgresql.org/docs/18/continuous-archiving.html?utm_source=chatgpt.com)]

##### 4. WAL 的三大用途

| 用途 | 核心作用 |
|--------|--------|
| Crash Recovery | 数据库崩溃后的恢复 |
| Replication | 将主库的数据变化同步到从库 |
| PITR | 将数据库恢复到指定历史时间点 |

后面学习的主从复制、备份和 CDC，其基础都与 WAL 有关。

##### 5. LSN：日志序列号

LSN（Log Sequence Number）用于标识 WAL 流中的位置。



```mermaid
flowchart TD
    n1["WAL Stream"]
    n2["[Record A][Record B][Record C][Record D]"]
    n3["LSN 1 LSN 3"]
    n1 --> n2
    n2 --> n3
```



它类似于 Kafka 的 Offset 或 Redis 主从复制中的复制偏移量。

可以查询当前 WAL 位置：

```sql
SELECT pg_current_wal_lsn();
```

LSN 经常用于数据库恢复、复制进度和 CDC 消费进度管理。

#### 四、Checkpoint：检查点机制

##### 1. 为什么需要 Checkpoint？

假设数据库已经连续运行一年，期间不断产生 WAL。

如果每次数据库重启都必须从一年前开始重放全部日志，恢复时间将非常长。

因此 PostgreSQL 使用 Checkpoint（检查点）机制。



```mermaid
flowchart TD
    n1["WAL时间线"]
    n2["修改A 修改B 修改C 修改D 修改E"]
    n3["Checkpoint"]
    n4["└ 后续恢复范围"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



Checkpoint 会将相关脏数据页写入持久化存储，并记录后续崩溃恢复所需要的日志起点。

数据库发生故障时，可以从最近成功完成的检查点所记录的 redo 起点开始恢复，而不需要重放全部历史 WAL。

##### 2. Checkpoint 的主要作用

| 作用 | 说明 |
|--------|--------|
| 缩短恢复时间 | 减少需要重放的 WAL |
| 持久化数据页 | 将需要持久化的脏页写入磁盘 |
| 管理 WAL 空间 | 允许回收不再需要的历史日志 |

##### 3. Checkpoint 是否越频繁越好？

不是。

| 检查点频率 | 优点 | 缺点 |
|--------|--------|--------|
| 较高 | 通常恢复时间较短 | 数据页写入压力较大 |
| 较低 | 降低部分重复刷盘开销 | 可能增加 WAL 空间和恢复时间 |

PostgreSQL 通过 `checkpoint_timeout`、`max_wal_size`、`checkpoint_completion_target` 等参数控制检查点及其写入过程。[[PostgreSQL: Documentation: 18: 28.5. WAL Configuration](https://www.postgresql.org/docs/18/wal-configuration.html?utm_source=chatgpt.com)]

##### 4. WAL 与 Checkpoint 的关系

```mermaid
flowchart TD
    n1["WAL"]
    n2["保证数据库修改能够被恢复"]
    n1 --> n2
    n3["Checkpoint"]
    n4["将恢复所需的日志范围控制在合理大小"]
    n3 --> n4
    n5["Shared Buffers"]
    n6["提高数据页访问与修改效率"]
    n5 --> n6
```

三者共同构成 PostgreSQL 的主要写入与恢复机制。

#### 五、MySQL 的三种核心日志

MySQL 面试经常询问 Redo Log、Undo Log 和 Binlog。

理解这三种日志，重点不是记住它们的文件格式，而是搞清楚各自解决什么问题。

##### 1. Redo Log：重做日志

Redo Log 属于 InnoDB 存储引擎，主要用于崩溃恢复。

```mermaid
flowchart TD
    n1["更新数据"]
    n2["修改Buffer Pool"]
    n3["记录Redo Log"]
    n4["事务提交"]
    n5["后续写入磁盘数据页"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

如果数据库宕机时部分脏页尚未写入磁盘，可以利用 Redo Log 恢复相应的数据页修改。

它与 PostgreSQL WAL 在崩溃恢复方面的设计思想非常相似。

##### 2. Undo Log：回滚日志

Undo Log 主要承担两个功能：

- 事务回滚。
- 为 MVCC 提供历史版本信息。

例如：



```mermaid
flowchart TD
    n1["初始余额：1000"]
    n2["事务执行 UPDATE 800"]
    n3["Undo Log 保存恢复旧版本所需的信息"]
    n1 --> n2
    n2 --> n3
```



如果事务回滚：



```mermaid
flowchart TD
    n1["ROLLBACK"]
    n2["根据Undo信息恢复"]
    n3["余额恢复为1000"]
    n1 --> n2
    n2 --> n3
```



如果其他事务的 Read View 需要读取旧版本，也可以通过 Undo 版本链重建余额为 1000 的数据。

PostgreSQL 则通过堆表元组版本和事务状态等机制实现相应的 MVCC 与回滚语义，经典堆表实现不需要 InnoDB 这种独立的 Undo Log 版本链。[[MySQL :: MySQL 8.4 Reference Manual :: 17.18.2 InnoDB Recovery](https://dev.mysql.com/doc/refman/8.4/en/innodb-recovery.html?utm_source=chatgpt.com); [MySQL :: MySQL 8.4 Reference Manual :: 17.3 InnoDB Multi-Versioning](https://dev.mysql.com/doc/refman/8.4/en/innodb-multi-versioning.html?utm_source=chatgpt.com)]

##### 3. Binlog：二进制日志

Binlog 属于 MySQL Server 层，主要用于记录数据库变化事件。

其主要用途：

```mermaid
flowchart TD
    n1["Binlog"]
    n2["主从复制"]
    n1 --> n2
    n3["增量数据恢复"]
    n1 --> n3
    n4["CDC 数据变更捕获"]
    n1 --> n4
    n5["数据同步"]
    n1 --> n5
```

MySQL Binlog 主要有三种记录格式：

| 格式 | 核心思想 |
|--------|--------|
| STATEMENT | 记录执行的 SQL 语句 |
| ROW | 记录数据行的变化 |
| MIXED | 根据情况混合使用 |

实际学习中重点理解 ROW 模式即可。

例如：

```sql
UPDATE users
SET quota = 900
WHERE id = 1;
```

ROW 格式会记录相应的数据行变更信息，而不是要求从库重新执行完全相同的原始 SQL 文本。

##### 4. 三种日志对比

| 对比维度 | Redo Log | Undo Log | Binlog |
|--------|--------|--------|--------|
| 所属层次 | InnoDB | InnoDB | MySQL Server |
| 核心功能 | 崩溃恢复 | 回滚与 MVCC | 复制、增量恢复 |
| 记录内容 | 数据页修改相关信息 | 恢复历史版本所需信息 | 数据变更事件 |
| 恢复方向 | 重做修改 | 撤销修改 | 重放数据变更 |
| PostgreSQL 对应机制 | WAL | 元组版本与事务状态 | WAL 及逻辑解码 |

最简单的记忆方式：



Redo Log：怎么恢复已经发生的修改？

Undo Log：怎么撤销修改、读取历史版本？

Binlog：数据库发生了哪些变化？

PostgreSQL WAL：崩溃恢复、复制、增量恢复等基础。



#### 六、MySQL 为什么需要两阶段提交？

这是 MySQL 日志体系中的经典面试题。

##### 1. Redo Log 与 Binlog 的一致性问题

假设 MySQL 执行：

```sql
UPDATE users
SET quota = 900
WHERE id = 1;
```

这次修改需要同时体现在 Redo Log 和 Binlog 中。

如果先提交 Redo Log，再写入 Binlog：



```mermaid
flowchart TD
    n1["Redo Log 提交成功"]
    n2["× 数据库宕机"]
    n3["Binlog 尚未写入"]
    n1 --> n2
    n2 --> n3
```



可能导致主库恢复后包含这次修改，但从库无法通过 Binlog 获得相应变化。

反过来，如果 Binlog 已经持久化，而 Redo Log 对应事务还没有进入可恢复的提交状态，同样可能出现一致性问题。

##### 2. 两阶段提交（Two-Phase Commit）

MySQL 通过内部两阶段提交机制协调 InnoDB 和 Binlog。

```mermaid
flowchart TD
    n1["事务执行"]
    n2["Redo Log：PREPARE"]
    n3["写入并按配置持久化 Binlog"]
    n4["Redo Log：COMMIT"]
    n5["事务完成"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

如果数据库在中间阶段发生故障，恢复时可以通过事务标识和 Binlog 判断已经进入 PREPARE 状态的事务应该提交还是回滚。

| 故障位置 | 简化恢复逻辑 |
|--------|--------|
| Redo PREPARE 之前 | 未完成事务回滚 |
| Redo PREPARE 后，Binlog 不完整 | 回滚对应事务 |
| Binlog 完整，Redo 尚未最终提交 | 完成对应事务提交 |
| Redo COMMIT 后 | 正常恢复已提交事务 |

上述过程以正常的持久化配置为前提，例如 `innodb_flush_log_at_trx_commit=1` 和 `sync_binlog=1`。[[MySQL :: MySQL 8.4 Reference Manual :: 7.4.4 The Binary Log](https://dev.mysql.com/doc/refman/8.4/en/binary-log.html?utm_source=chatgpt.com); [MySQL :: MySQL 8.4 Reference Manual :: 17.14 InnoDB Startup Options and System Variables](https://dev.mysql.com/doc/refman/8.4/en/innodb-parameters.html?utm_source=chatgpt.com)]

这套机制的核心目的是保证**存储引擎事务提交状态与 Binlog 中的事务记录一致**。

需要区分的是，这里讲的是 MySQL 内部日志协调的两阶段提交，与微服务之间的分布式事务 2PC 具有相似思想，但应用范围不同。

#### 七、VACUUM：PostgreSQL 为什么需要清理历史版本？

这是 PostgreSQL 特别重要的面试知识，需要与上一阶段的 MVCC 一起理解。

##### 1. 什么是死元组（Dead Tuple）？

PostgreSQL 更新数据时通常会生成新的元组版本。

例如连续修改 Agent 状态：



```mermaid
flowchart TD
    n1["V1：pending"]
    n2["V2：running"]
    n3["V3：succeeded"]
    n1 --> n2
    n2 --> n3
```



当 V1、V2 不再被任何相关事务需要时，就成为可以被清理的旧元组。

DELETE 同样会产生需要后续清理的元组版本。

如果一直不清理：



表中的物理记录

[有效数据] [旧版本] [旧版本] [已删除记录] [有效数据] [旧版本] ...



就可能导致：

- 表文件越来越大。
- 索引积累无效条目。
- 查询需要访问更多数据页。
- 缓冲区利用率下降。

这种现象通常称为 **Table Bloat（表膨胀）**。

##### 2. VACUUM 的作用

VACUUM 主要承担四项工作。

| 功能 | 作用 |
|--------|--------|
| 清理死元组 | 回收不再需要的旧版本 |
| 空间复用 | 让后续插入和更新使用空闲空间 |
| 维护可见性映射 | 帮助 Index Only Scan |
| 防止事务 ID 回卷 | 通过 Freeze 等机制维护事务可见性 |

手动执行：

```sql
VACUUM agent_runs;
```

普通 VACUUM 回收的空间通常用于数据库内部重新使用，并不会立即使整个表文件明显缩小。

##### 3. VACUUM 与 VACUUM FULL

| 对比维度 | VACUUM | VACUUM FULL |
|--------|--------|--------|
| 处理方式 | 清理旧版本并回收空间 | 重写整张表 |
| 文件大小 | 通常不会明显缩小 | 可以缩小 |
| 锁影响 | 通常允许正常读写 | 获取强排他表锁 |
| 额外磁盘空间 | 相对较少 | 重写期间需要额外空间 |
| 使用场景 | 日常维护 | 严重表膨胀治理 |

VACUUM FULL 会阻塞其他业务访问，因此不能作为普通的日常清理手段。

##### 4. Autovacuum：自动清理

PostgreSQL 提供 Autovacuum 机制，根据数据修改情况和事务 ID 使用情况，自动执行 VACUUM 和 ANALYZE。



```mermaid
flowchart TD
    n1["大量 INSERT / UPDATE / DELETE"]
    n2["Autovacuum 检查"]
    n3["┌ ┴ ┐"]
    n4["VACUUM ANALYZE"]
    n5["清理旧版本 更新统计信息"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



一般项目应该保持 Autovacuum 开启。

对于频繁修改任务状态、运行进度和执行统计的数据表，需要关注其清理效率。[[PostgreSQL: Documentation: 18: 24.1. Routine Vacuuming](https://www.postgresql.org/docs/18/routine-vacuuming.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 17: 24.1. Routine Vacuuming](https://www.postgresql.org/docs/17/routine-vacuuming.html?utm_source=chatgpt.com)]

##### 5. 如何查看表的死元组数量？

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum,
    last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
```

| 指标 | 含义 |
|--------|--------|
| n_live_tup | 估计的有效元组数量 |
| n_dead_tup | 估计的死元组数量 |
| last_autovacuum | 最近一次自动 VACUUM |
| last_autoanalyze | 最近一次自动 ANALYZE |

如果某张表长期积累大量死元组，可以检查长事务、更新频率和 Autovacuum 配置。

##### 6. HOT Update：减少索引更新开销

PostgreSQL 通常需要为新元组版本维护索引，但某些更新实际上并不涉及索引字段。

例如：

```sql
UPDATE agent_runs
SET runtime_metadata = '{"progress": 80}'
WHERE id = 1001;
```

如果修改的字段不影响相关索引，并且原数据页具有足够空间，PostgreSQL 可以采用 HOT（Heap-Only Tuple）更新，避免为新版本建立普通索引条目。



```mermaid
flowchart TD
    n1["普通更新："]
    n2["旧元组 新元组"]
    n3["维护索引"]
    n4["HOT更新："]
    n5["索引 原位置 同页新版本"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这可以降低索引维护和写入开销。[[PostgreSQL: Documentation: 18: 66.7. Heap-Only Tuples (HOT)](https://www.postgresql.org/docs/18/storage-hot.html?utm_source=chatgpt.com)]

这也解释了为什么不应该给频繁变化的进度字段、计数器和运行时元数据随意建立索引。

#### 八、ANALYZE：数据库如何了解数据分布？

上一阶段学习过查询优化器，它需要根据数据分布选择执行计划。

ANALYZE 就是负责收集这些统计信息的机制。

```sql
ANALYZE agent_runs;
```

主要统计内容包括：

| 统计信息 | 用途 |
|--------|--------|
| 行数估计 | 判断扫描成本 |
| 不同值数量 | 估计查询过滤能力 |
| NULL 比例 | 估计空值查询结果 |
| 高频值及频率 | 识别数据分布不均 |
| 直方图 | 估计范围查询结果 |

例如某张任务表具有如下分布：

```text
succeeded：98%

failed：1.5%

pending：0.5%
```

查询 succeeded 时可能更适合顺序扫描，而查询 pending 时可能更适合索引扫描。

优化器通过统计信息进行这种判断。

##### VACUUM 与 ANALYZE 的区别

| 命令 | 核心职责 |
|--------|--------|
| VACUUM | 管理历史版本与空间 |
| ANALYZE | 更新查询优化器统计信息 |
| VACUUM ANALYZE | 同时执行两项工作 |

#### 九、PostgreSQL 的进程模型

Redis 主要使用事件驱动的网络模型，而 PostgreSQL 传统上采用多进程架构。



```mermaid
flowchart TD
    n1["FastAPI 客户端A Backend Process A"]
    n2["FastAPI 客户端B Backend Process B"]
    n3["FastAPI 客户端C Backend Process C"]
    n4["Shared Buffers"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



每个普通客户端数据库连接通常对应一个 PostgreSQL 后端进程。

除此之外，还有一些后台进程负责数据库维护。

| 进程 | 主要职责 |
|--------|--------|
| Backend | 处理客户端 SQL |
| Checkpointer | 执行检查点 |
| Background Writer | 写出部分脏数据页 |
| WAL Writer | 处理 WAL 的后台写入与同步 |
| Autovacuum | 自动清理与统计维护 |
| WAL Sender | 向从库发送 WAL |
| WAL Receiver | 在从库接收 WAL |

##### 为什么数据库需要连接池？

如果每一个 HTTP 请求都创建新的 PostgreSQL 连接，就会产生连接建立、认证和后端进程资源开销。

因此应用通常通过连接池复用数据库连接。



```mermaid
flowchart TD
    n1["1000个HTTP请求"]
    n2["数据库连接池：20个连接"]
    n3["PostgreSQL：处理数据库操作"]
    n1 --> n2
    n2 --> n3
```



对于使用多个 FastAPI Worker 的系统，还需要注意每个 Worker 可能拥有独立的连接池。

例如：



4个FastAPI Worker

每个Worker连接池最大20个连接

总连接数可能达到80个



SQLAlchemy 连接池、PgBouncer 和异步连接管理将在下一阶段重点学习。

#### 十、PostgreSQL 主从复制

持久化解决的是数据库重启后的数据恢复，而复制解决的是多个数据库节点之间的数据冗余与同步。

##### 1. 物理流复制（Physical Streaming Replication）

PostgreSQL 可以通过流式传输 WAL，将主库的数据变化同步到备用节点。

|  |
|---|
|  |
|  |


基本流程：



1. 建立主库的基础数据副本

2. 持续接收主库产生的WAL

3. 在从库重放WAL

4. 使主从数据逐渐保持同步



支持只读查询的备用节点通常称为 Hot Standby。

##### 2. 异步复制与同步复制

**异步复制：**



```mermaid
flowchart TD
    n1["主库执行事务"]
    n2["本地WAL持久化"]
    n3["返回提交成功"]
    n4["异步同步至从库"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



优点是事务提交延迟较低，缺点是主库故障时，尚未同步到从库的数据可能丢失。

**同步复制：**



```mermaid
flowchart TD
    n1["主库执行事务"]
    n2["本地WAL持久化"]
    n3["等待指定从库确认"]
    n4["返回提交成功"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



同步复制通过等待从库确认提高数据可靠性，但也会增加事务提交延迟，并可能受到同步从库故障的影响。

PostgreSQL 流复制默认采用异步方式。[[PostgreSQL: Documentation: 19: 26.2. Log-Shipping Standby Servers](https://www.postgresql.org/docs/current/warm-standby.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 16: 27.2. Log-Shipping Standby Servers](https://www.postgresql.org/docs/16/warm-standby.html?utm_source=chatgpt.com)]

##### 3. synchronous_commit

PostgreSQL 可以控制提交时等待的持久化或复制程度。

| 配置值 | 等待目标 |
|--------|--------|
| off | 不等待本地 WAL 持久化就可以返回 |
| local | 等待本地 WAL 持久化 |
| on | 等待本地持久化；配置同步从库后，还等待相应从库持久化 |
| remote_write | 进一步等待同步从库完成操作系统层面的写入 |
| remote_apply | 等待同步从库持久化并重放事务 |

对于正常业务系统，理解默认提交行为以及同步、异步复制的区别即可，无需背诵所有配置。

##### 4. 读写分离与复制延迟

主从复制允许主库负责写入，从库承担部分读取流量。

|  |
|---|
|  |


但是异步复制可能存在延迟。

例如：

```mermaid
flowchart TD
    n1["用户创建Agent"]
    n2["主库提交成功"]
    n3["用户立即查询Agent列表"]
    n4["请求被发送至从库"]
    n5["从库尚未完成复制"]
    n6["新Agent暂时不可见"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```

常见解决方案：

- 写入后的关键读取访问主库。
- 对一致性要求不高的查询使用从库。
- 通过复制进度判断从库是否已经重放相关事务。
- 对关键业务采用适当的同步复制策略。

对于 Agent 执行资格、权限校验、审批结果和任务状态转换，通常更适合访问权威主库。

#### 十一、逻辑复制与 CDC

##### 1. 物理复制与逻辑复制

物理复制主要同步数据库底层 WAL 变化，逻辑复制则从 WAL 中提取具有业务意义的数据变更。



```mermaid
flowchart TD
    n1["物理复制："]
    n2["Primary WAL记录 Standby"]
    n3["逻辑复制："]
    n4["Primary 逻辑解码 INSERT / UPDATE / DELETE事件"]
    n5["目标数据库或系统"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



| 对比维度 | 物理复制 | 逻辑复制 |
|--------|--------|--------|
| 复制层次 | 底层存储变化 | 逻辑数据变化 |
| 复制范围 | 通常整个数据库集群 | 可以选择特定表 |
| 典型应用 | 高可用备用库 | 数据同步、迁移 |
| 数据消费形式 | WAL重放 | 逻辑变更事件 |

PostgreSQL 逻辑复制采用 Publication（发布）和 Subscription（订阅）机制。[[PostgreSQL: Documentation: 18: Chapter 29. Logical Replication](https://www.postgresql.org/docs/18/logical-replication.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 18: 26.1. Comparison of Different Solutions](https://www.postgresql.org/docs/18/different-replication-solutions.html?utm_source=chatgpt.com)]

##### 2. CDC 是什么？

CDC（Change Data Capture，变更数据捕获）用于将数据库中的数据变化转换为可被其他系统消费的事件。



```mermaid
flowchart TD
    n1["PostgreSQL"]
    n2["WAL"]
    n3["逻辑解码"]
    n4["CDC Connector"]
    n5["├ Kafka"]
    n6["├ 搜索引擎"]
    n7["├ 数据仓库"]
    n8["└ 缓存失效服务"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



例如之前学习 Redis 缓存一致性时提到的方案：



```mermaid
flowchart TD
    n1["修改数据库中的Agent配置"]
    n2["数据库产生变更日志"]
    n3["CDC 捕获变更"]
    n4["Redis 删除对应配置缓存"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



在 RAG 系统中，也可以通过 CDC 捕获文档元数据变化，再触发向量索引更新任务。

MySQL 通常基于 Binlog 实现 CDC，PostgreSQL 通常基于 WAL 逻辑解码实现。

##### 3. Replication Slot：复制槽

复制槽用于跟踪复制消费者仍然需要哪些 WAL 数据，使数据库能够保留尚未被相关消费者处理的日志。



主库最新LSN：10000

消费者处理到：8000

复制槽要求保留必要的历史WAL



如果 CDC 消费者长时间停止，而复制槽仍然要求保留历史 WAL，就可能造成磁盘空间持续增长。

因此使用 CDC 或复制槽时，需要监控消费进度和 WAL 保留量。[[PostgreSQL: Documentation: 18: 19.6. Replication](https://www.postgresql.org/docs/18/runtime-config-replication.html?utm_source=chatgpt.com)]

#### 十二、数据库备份与故障恢复

需要区分四个经常被混淆的概念。

| 技术 | 解决的问题 |
|--------|--------|
| 持久化 | 数据库重启后恢复数据 |
| 主从复制 | 建立实时或近实时数据副本 |
| 高可用 | 主库故障后恢复业务服务 |
| 备份 | 恢复历史数据，应对误删除和严重故障 |

例如开发人员误执行：

```sql
DELETE FROM evaluation_results;
```

这次删除操作会产生 WAL，并可能同步到所有从库。

因此主从复制不能替代独立备份。

##### 1. 逻辑备份：pg_dump

PostgreSQL 可以通过 `pg_dump` 导出数据库结构和数据。

```bash
pg_dump -U postgres -d agenthub -Fc -f agenthub.dump
```

其中 `-Fc` 表示使用自定义归档格式。

恢复到已经创建的目标数据库：

```bash
pg_restore -U postgres -d agenthub_restore agenthub.dump
```

这种方式非常适合个人项目的数据库备份、环境迁移和测试数据恢复。

##### 2. 物理备份：pg_basebackup

物理备份主要保存数据库集群的实际存储文件及恢复所需信息。

PostgreSQL 提供 `pg_basebackup` 工具，可以用于建立物理基础备份以及初始化备用服务器。

| 对比维度 | 逻辑备份 | 物理备份 |
|--------|--------|--------|
| 备份内容 | 数据库逻辑结构及数据 | 数据库存储文件 |
| 常用工具 | pg_dump | pg_basebackup |
| 恢复粒度 | 可以选择表等对象 | 通常整个数据库集群 |
| 版本迁移 | 相对灵活 | 受版本和存储兼容性限制 |
| 典型场景 | 项目迁移、日常备份 | 大规模恢复、主从复制 |

##### 3. PITR：时间点恢复

PITR（Point-in-Time Recovery）可以将数据库恢复到特定历史时间点。

其核心机制是：



基础物理备份 + 连续归档的WAL = 恢复到指定时间点



例如：



08:00   完成基础备份

09:00   创建评测任务

10:00   保存评测结果

10:30   误删除所有评测结果

11:00   发现问题



可以在独立恢复环境中加载基础备份，并重放 WAL 至误删除之前的时间点，再根据业务需要恢复相关数据。

PITR 是数据库灾难恢复中非常重要的能力，需要基础物理备份和完整的相关 WAL 归档。[[PostgreSQL: Documentation: 18: 25.3. Continuous Archiving and Point-in-Time Recovery (PITR)](https://www.postgresql.org/docs/18/continuous-archiving.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 18: 25.3. Continuous Archiving and Point-in-Time Recovery (PITR)](https://www.postgresql.org/docs/18/continuous-archiving.html?utm_source=chatgpt.com)]

#### 十三、数据库高可用与扩展

##### 1. 高可用（High Availability）

高可用的目标是尽可能减少服务故障造成的业务中断。



```mermaid
flowchart TD
    n1["正常状态："]
    n2["FastAPI Primary A"]
    n3["Standby B"]
    n4["故障状态："]
    n5["FastAPI Primary A ×"]
    n6["Standby B 提升为主库"]
    n7["FastAPI Primary B"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



PostgreSQL 本身提供复制和备用节点提升能力，自动故障检测、选主、客户端路由和防脑裂通常需要额外的协调机制。

常见方案包括 Patroni、etcd、HAProxy 等组件的组合。

##### 2. RPO 与 RTO

之前学习 Redis 时已经接触过这两个指标。

| 指标 | 含义 |
|--------|--------|
| RPO | 能够接受的数据丢失范围 |
| RTO | 能够接受的业务恢复时间 |

例如：

```text
RPO = 5分钟

允许最坏情况下丢失故障前5分钟的数据。

RTO = 1分钟

希望数据库故障后1分钟内恢复服务。
```

同步复制、异步复制、备份频率和故障转移机制都会影响这两个指标。

#### 十四、分区、分库分表与数据库扩展

这部分了解设计思想即可，目前没有必要深入复杂分布式数据库架构。

##### 1. 表分区（Partitioning）

PostgreSQL 支持将一张逻辑表拆分为多个物理分区。

例如 AgentHub 的执行日志不断增长，可以按照月份进行分区。

```mermaid
flowchart TD
    n1["agent_events"]
    n2["agent_events_2026_10"]
    n1 --> n2
    n3["agent_events_2026_11"]
    n1 --> n3
    n4["agent_events_2026_12"]
    n1 --> n4
    n5["agent_events_2027_01"]
    n1 --> n5
```

SQL 示例：

```sql
CREATE TABLE agent_events (
    id BIGINT,
    created_at TIMESTAMPTZ NOT NULL,
    payload JSONB
)
PARTITION BY RANGE (created_at);
```

创建一个月度分区：

```sql
CREATE TABLE agent_events_2026_12
PARTITION OF agent_events
FOR VALUES FROM ('2026-12-01 00:00:00+08')
TO ('2027-01-01 00:00:00+08');
```

查询指定时间范围时，数据库可以通过 Partition Pruning（分区裁剪），只访问相关分区。



```mermaid
flowchart TD
    n1["查询2026年12月日志"]
    n2["分区裁剪"]
    n3["只访问 agent_events_2026_12"]
    n1 --> n2
    n2 --> n3
```



分区还可以方便历史日志归档和批量清理。

##### 2. 分库分表（Sharding）

分库分表是将数据分散到多个表或数据库节点中。

例如根据 tenant_id 进行分片：

|  |
|---|
|  |


优点是扩展存储容量和并发处理能力。

代价是跨分片事务、关联查询、全局唯一标识、数据迁移和运维管理变得更加复杂。

##### 3. 几种扩展方式对比

| 技术 | 核心作用 |
|--------|--------|
| 增加 CPU、内存 | 单机垂直扩展 |
| 索引优化 | 降低查询成本 |
| Redis 缓存 | 减少数据库访问 |
| 读写分离 | 扩展读取能力 |
| 表分区 | 管理大型数据表 |
| 分库分表 | 扩展多节点存储与读写能力 |

通常优先考虑 SQL 优化、合理索引、连接池和缓存。当单实例确实成为容量或吞吐量瓶颈后，再考虑更加复杂的扩展架构。

### 第二部分：结合自己的 AI Agent 项目

#### 十五、AgentHub 的数据库存储优化

AgentHub 中不同类型的数据，具有不同的读写特征。

| 数据类型 | 访问特征 | 推荐设计 |
|--------|--------|--------|
| Agent 配置 | 读多写少 | 普通关系表、JSONB、Redis 缓存 |
| Agent 运行状态 | 高频更新 | 紧凑记录、短事务 |
| 工具调用记录 | 持续追加 | 按 run_id 建立索引 |
| 执行证据 | 写入后较少修改 | 持久化、版本绑定、审计 |
| 评测结果 | 批量写入、聚合查询 | 联合索引、批量插入 |
| 执行事件日志 | 数据持续增长 | 时间索引、必要时分区 |
| 大型工具返回结果 | 数据体积较大 | TOAST 或外部对象存储 |
| 实时进度 | 高频更新、可重建 | Redis 缓存 |

##### 1. 减少 PostgreSQL 高频更新压力

假设 Agent 执行一个任务，需要不断更新实时进度：

```text
progress = 1
progress = 2
progress = 3
...
progress = 100
```

如果每次进度变化都写入 PostgreSQL，就会增加 WAL、元组版本、索引维护和 VACUUM 压力。

可以进行分层设计：



```mermaid
flowchart TD
    n1["Agent Worker"]
    n2["├ 实时进度 Redis Hash"]
    n3["├ 关键阶段变化 PostgreSQL"]
    n4["└ 最终结果与证据 PostgreSQL"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



将高频、可重建的临时状态与需要可靠持久化的业务状态分离。

这就是 PostgreSQL 与 Redis 协同工作的典型场景。

##### 2. 批量评测结果写入

假设一次评测产生 1000 条用例结果。

逐条提交：



```mermaid
flowchart TD
    n1["INSERT COMMIT"]
    n2["..."]
    n1 --> n2
```



会产生大量事务提交与网络通信开销。

可以根据任务可靠性要求进行合理批量写入：

```sql
INSERT INTO evaluation_results (
    run_id, test_case_id, score
)
VALUES
    (:run_id, 1, 0.95),
    (:run_id, 2, 0.86),
    (:run_id, 3, 0.92);
```

对于大规模数据导入，PostgreSQL 还提供 `COPY`，通常比逐条 INSERT 更高效。

需要实时恢复的独立用例可以及时提交，批量导入历史数据集则更适合集中写入。

#### 十六、个人项目的数据库部署建议

对于目前的 AgentHub 和 Interview-Forge，可以先使用比较简单的部署架构。

|  |
|---|
|  |
|  |


现阶段最值得做的事情：

| 优先级 | 工作内容 |
|--------|--------|
| P0 | 使用持久化数据卷保存数据库文件 |
| P0 | 建立数据库定期备份机制 |
| P0 | 实际验证备份能否恢复 |
| P0 | 保持 Autovacuum 正常运行 |
| P0 | 正确配置连接池 |
| P1 | 监控慢查询与长事务 |
| P1 | 监控表膨胀、WAL 和磁盘空间 |
| P2 | 主从复制与自动故障转移 |
| P2 | CDC、分区、分库分表 |

对于当前个人项目，不需要为了简历技术栈而部署复杂数据库集群。单实例 PostgreSQL 配合可靠备份、合理索引和连接管理，通常已经能够满足开发和实验需求。

这里的部署方案是根据你的项目类型给出的参考架构，具体资源配置需要根据实际数据规模和并发量确定。

### 第三部分：高频面试题与结构化回答

#### Q1. 数据库为什么需要 WAL？

WAL 是预写日志机制，其核心原则是在修改后的数据页写入持久化存储之前，先保证对应日志已经持久化。

通过这种方式，数据库在事务提交时不需要立即将所有脏数据页写入磁盘，而可以通过顺序日志写入降低提交开销。

发生崩溃时，可以通过日志重放恢复尚未写入磁盘的数据修改。

PostgreSQL 的 WAL 同时也是物理复制、逻辑解码和时间点恢复的重要基础。

#### Q2. 什么是脏页？为什么不立即刷盘？

脏页是指内存中已经被修改，但相应磁盘数据页尚未完成同步的页面。

数据库通过缓存和延迟刷盘，将多次数据修改合并处理，减少频繁随机 I/O。

为了保证事务持久性，数据库采用 WAL 或 Redo Log 记录修改，在发生崩溃时通过日志恢复未完成的数据页写入。

#### Q3. 什么是 Checkpoint？有什么作用？

Checkpoint 是数据库用于管理脏数据页写入和崩溃恢复范围的机制。

它通过持久化相关数据页并记录恢复起点，使数据库重启时不需要重放全部历史日志。

检查点还可以帮助数据库回收不再需要的日志空间。

检查点过于频繁可能增加磁盘写入压力，间隔过长则可能增加恢复时间和日志空间占用，因此需要在性能和恢复成本之间进行平衡。

#### Q4. MySQL 的 Redo Log、Undo Log、Binlog 有什么区别？

三种日志分别解决不同的问题。

Redo Log 属于 InnoDB，主要用于崩溃恢复，保证尚未刷盘的数据页修改能够恢复。

Undo Log 同样属于 InnoDB，主要用于事务回滚和 MVCC 历史版本管理。

Binlog 属于 MySQL Server 层，主要记录数据库变更事件，用于主从复制、增量恢复和 CDC。

三者共同支持事务管理、数据持久化与分布式数据同步。

#### Q5. MySQL 为什么需要两阶段提交？

因为 Redo Log 和 Binlog 分别属于存储引擎层和 Server 层，两者都需要准确反映事务的提交结果。

如果分别独立提交，数据库在中间阶段宕机，就可能造成存储引擎数据状态与 Binlog 记录不一致。

MySQL 通过 Redo Log Prepare、Binlog 写入和 Redo Log Commit 等阶段协调事务提交，并在崩溃恢复时根据事务状态决定提交或回滚，从而保障两种日志的一致性。

#### Q6. PostgreSQL 的 WAL 与 MySQL 的 Redo Log、Binlog 有什么区别？

PostgreSQL 的 WAL 主要记录数据库存储层的修改，用于崩溃恢复，同时支持物理复制、时间点恢复和逻辑解码。

MySQL 则将相关职责分配给不同日志，Redo Log 主要用于 InnoDB 崩溃恢复，Binlog 主要用于复制和增量恢复。

两者都采用预写日志思想实现可靠的数据存储，但日志分层和数据复制架构有所不同。

#### Q7. PostgreSQL 为什么需要 VACUUM？

PostgreSQL 通过保存在堆表中的多个元组版本实现 MVCC，数据更新和删除后可能产生不再需要的历史版本。

VACUUM 用于清理这些历史版本、回收可复用空间、维护可见性映射，并防止事务 ID 回卷问题。

如果长期无法有效清理旧版本，可能导致表膨胀、索引膨胀和查询性能下降。

#### Q8. VACUUM、VACUUM FULL 和 ANALYZE 有什么区别？

VACUUM 主要清理不再需要的元组版本，使相应空间可以重新使用。

VACUUM FULL 通过重写整张表回收磁盘空间，但需要较强的表锁，执行成本和业务影响较大。

ANALYZE 则用于收集数据分布和行数等统计信息，帮助查询优化器选择合适的执行计划。

PostgreSQL 通常通过 Autovacuum 自动执行常规 VACUUM 和 ANALYZE。

#### Q9. 为什么长事务会导致 PostgreSQL 表膨胀？

PostgreSQL 通过 MVCC 保留多个数据版本。

当长事务仍然需要访问旧版本时，VACUUM 无法安全清理这些元组。

如果数据库持续产生更新和删除操作，历史版本就可能不断累积，导致表膨胀和空间利用率下降。

因此在应用开发中，应尽量缩短事务持续时间，避免在数据库事务中执行长时间的模型调用和网络请求。

#### Q10. PostgreSQL 如何实现主从复制？

PostgreSQL 通常通过 WAL 流复制建立主从关系。

主库执行写操作并生成 WAL，从库持续接收并重放 WAL，从而建立与主库对应的数据副本。

异步复制具有较低的事务提交延迟，但可能存在复制延迟和故障时的数据丢失。

同步复制通过等待指定从库确认提高数据可靠性，但需要承担额外的提交延迟和可用性成本。

#### Q11. 什么是读写分离？如何解决主从复制延迟？

读写分离是将写请求交给主库，将部分读取请求分配给从库，以提高系统的读取能力。

由于异步复制存在延迟，写入成功后立即访问从库可能读到旧数据。

常见解决方案包括关键读取访问主库、写后读访问主库、等待从库达到指定复制进度，以及采用适当的同步复制策略。

#### Q12. 什么是 CDC？PostgreSQL 和 MySQL 如何实现 CDC？

CDC 是数据库变更数据捕获技术，用于将 INSERT、UPDATE 和 DELETE 等数据变化转换为可被外部系统消费的事件。

PostgreSQL 通常通过 WAL 逻辑解码实现 CDC，MySQL 通常基于 Binlog 实现。

CDC 可以用于缓存失效、搜索索引更新、数据仓库同步和事件驱动架构。

#### Q13. 数据库持久化、复制、高可用与备份有什么区别？

持久化解决数据库重启后的数据恢复问题。

复制通过多个数据库节点保存数据副本，提高数据冗余能力。

高可用通过故障检测、节点提升和流量切换缩短服务中断时间。

备份则保存可用于历史恢复的数据副本，主要应对误删除、逻辑错误和严重灾难。

四种机制分别解决不同层次的可靠性问题，需要结合使用。

#### Q14. 什么是 PITR？数据库误删除后如何恢复？

PITR 是时间点恢复，通过加载基础物理备份并重放连续归档的 WAL，将数据库恢复到指定历史时间点。

发生误删除时，可以选择误操作之前的时间作为恢复目标，在独立环境中恢复数据库，并提取需要找回的数据。

其前提是拥有有效的基础备份以及完整的相关日志归档。

#### Q15. 数据库分区与分库分表有什么区别？

数据库分区主要将一张逻辑表拆分为多个物理分区，便于大型表的查询裁剪、数据管理和历史归档。

分库分表则将数据分散到不同表或数据库节点，以扩展存储容量和系统处理能力。

分区通常由数据库内部管理，而跨节点分片还需要处理路由、跨分片事务和分布式查询等问题，因此系统复杂度更高。

### 第四部分：本阶段重点总结

#### 一、PostgreSQL 与 MySQL 核心知识对照

| 知识点 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 默认数据页大小 | 8KB | 16KB |
| 表数据组织 | Heap Table | 聚簇索引 |
| 数据页缓存 | Shared Buffers | Buffer Pool |
| 崩溃恢复 | WAL | Redo Log |
| 事务回滚 | MVCC、事务状态等 | Undo Log |
| 历史版本 | 堆表元组 | Undo 版本链 |
| 历史版本清理 | VACUUM | Purge |
| 日志复制 | WAL | Binlog |
| CDC | WAL 逻辑解码 | Binlog |
| 统计信息更新 | ANALYZE | ANALYZE TABLE |
| 逻辑备份工具 | pg_dump | mysqldump |

#### 二、知识学习优先级

| 知识点 | 重要程度 | 掌握要求 |
|--------|--------|--------|
| WAL 与崩溃恢复 | ★★★★★ | 重点掌握 |
| Redo、Undo、Binlog | ★★★★★ | MySQL 面试重点 |
| VACUUM 与 Autovacuum | ★★★★★ | PostgreSQL 面试重点 |
| Shared Buffers 与脏页 | ★★★★☆ | 理解原理 |
| Checkpoint | ★★★★☆ | 理解工作机制 |
| MySQL 两阶段提交 | ★★★★☆ | 掌握基本流程 |
| 同步与异步复制 | ★★★★☆ | 理解可靠性权衡 |
| 数据库备份与 PITR | ★★★★☆ | 项目开发实用知识 |
| CDC | ★★★★☆ | 联系缓存与消息队列 |
| TOAST 与 HOT Update | ★★★☆☆ | 理解基本作用 |
| 表分区、分库分表 | ★★★☆☆ | 了解适用场景 |
| 数据库集群详细部署 | ★★☆☆☆ | 暂时不深入 |

#### 三、本阶段知识体系

```mermaid
flowchart TD
    n1["数据库存储、日志与高可用"]
    n2["存储机制"]
    n1 --> n2
    n3["Page / Tuple"]
    n2 --> n3
    n4["Heap Table"]
    n2 --> n4
    n5["TOAST"]
    n2 --> n5
    n6["Shared Buffers"]
    n2 --> n6
    n7["Dirty Page"]
    n2 --> n7
    n8["日志机制"]
    n1 --> n8
    n9["PostgreSQL WAL"]
    n8 --> n9
    n10["Checkpoint"]
    n8 --> n10
    n11["MySQL Redo Log"]
    n8 --> n11
    n12["Undo Log"]
    n8 --> n12
    n13["Binlog"]
    n8 --> n13
    n14["两阶段提交"]
    n8 --> n14
    n15["数据维护"]
    n1 --> n15
    n16["VACUUM"]
    n15 --> n16
    n17["Autovacuum"]
    n15 --> n17
    n18["ANALYZE"]
    n15 --> n18
    n19["HOT Update"]
    n15 --> n19
    n20["表膨胀"]
    n15 --> n20
    n21["数据复制"]
    n1 --> n21
    n22["物理流复制"]
    n21 --> n22
    n23["同步 / 异步复制"]
    n21 --> n23
    n24["读写分离"]
    n21 --> n24
    n25["逻辑复制"]
    n21 --> n25
    n26["CDC"]
    n21 --> n26
    n27["可靠性与扩展"]
    n1 --> n27
    n28["逻辑备份 / 物理备份"]
    n27 --> n28
    n29["PITR"]
    n27 --> n29
    n30["高可用"]
    n27 --> n30
    n31["RPO / RTO"]
    n27 --> n31
    n32["分区与分库分表"]
    n27 --> n32
```

至此，第五阶段完成。数据库的主要理论知识已经基本覆盖。

**第六阶段：Python、SQLAlchemy 与 FastAPI 数据库开发。**

下一阶段将从数据库理论转向实际工程开发，也是与你的就业方向最直接相关的章节。重点学习：

- ORM 的本质以及 SQLAlchemy Core 与 ORM 的区别。
- Engine、Connection、Session 的关系。
- `flush()`、`commit()`、`rollback()`、`refresh()`。
- 同步与异步数据库访问。
- FastAPI 数据库依赖注入。
- 数据库连接池及连接耗尽问题。
- Alembic 数据库迁移。
- N+1 查询、懒加载与预加载。
- Repository、Service 与事务边界。

这一阶段需要重点理解 Python 应用究竟是如何与 PostgreSQL 进行交互的，以及如何编写可靠、规范的数据库访问代码。

2026/12/13 20:18:46 · gpt-6-2-thinking

> **已搜索 8 个网站**
>
>
>
> 思考了 1m 28s

## 6. Python、SQLAlchemy 与 FastAPI

### 本章结构图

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

前五个阶段主要学习数据库本身的知识，包括 SQL、数据建模、索引、事务、MVCC 和持久化。

这一阶段开始转向真正的后端工程开发，重点理解 **Python 应用如何访问 PostgreSQL，以及如何管理数据库连接、事务和数据模型。**

对于你的 AI Agent 开发与 Python 后端求职方向，这一阶段的重要性非常高。SQLAlchemy、Alembic、数据库连接池和异步数据库访问都是实际项目中的常用技术。

本阶段主要学习：

- Python 数据库驱动与 ORM。
- SQLAlchemy Core 与 ORM。
- Engine、Connection、Session。
- flush、commit、rollback、refresh。
- 异步数据库访问与 FastAPI 集成。
- 数据库连接池。
- Alembic 数据库迁移。
- N+1 查询、懒加载与预加载。
- SQL 注入与参数化查询。
- Repository、Service 与事务边界。

### 第一部分：核心知识学习

#### 一、Python 如何访问 PostgreSQL？

首先建立整个数据库访问体系的认识。

```mermaid
flowchart TD
    n1["FastAPI"]
    n2["Service 业务逻辑"]
    n3["SQLAlchemy"]
    n4["数据库驱动 psycopg / asyncpg"]
    n5["PostgreSQL"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

这些组件分别承担不同的职责。

| 组件 | 核心职责 |
|--------|--------|
| FastAPI | 接收 HTTP 请求 |
| SQLAlchemy | 构建 SQL、对象映射、事务与连接管理 |
| psycopg | Python PostgreSQL 数据库驱动 |
| asyncpg | 异步 PostgreSQL 数据库驱动 |
| PostgreSQL | 执行 SQL、存储数据、管理事务 |

##### 1. 什么是数据库驱动？

数据库驱动负责实现 Python 与数据库之间的通信，包括建立连接、发送 SQL、绑定参数、接收查询结果等。

使用 psycopg 直接访问数据库：

```python
import psycopg

with psycopg.connect(
    "postgresql://user:password@localhost:5432/agenthub"
) as conn:

    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT id, name FROM agents WHERE id = %s",
            (1001,)
        )

        result = cursor.fetchone()
        print(result)
```

这里涉及两个重要对象：

| 对象 | 作用 |
|--------|--------|
| Connection | 表示与数据库建立的连接 |
| Cursor | 执行 SQL 并读取查询结果 |

直接使用数据库驱动已经可以完成所有基本数据库操作，但大型项目通常还需要管理对象映射、连接复用、表关系和事务，因此会进一步引入 SQLAlchemy。

##### 2. 常见 Python 数据库驱动

| 驱动 | 对应数据库 | 特点 |
|--------|--------|--------|
| psycopg2 | PostgreSQL | 经典同步驱动 |
| psycopg（psycopg 3） | PostgreSQL | 支持同步与异步 |
| asyncpg | PostgreSQL | 原生异步驱动 |
| PyMySQL | MySQL | Python 同步驱动 |
| asyncmy | MySQL | 异步驱动 |

对于 FastAPI + PostgreSQL 项目，重点掌握以下两种组合即可：



同步开发：SQLAlchemy + psycopg

异步开发：SQLAlchemy + asyncpg 或 SQLAlchemy + psycopg 异步接口



#### 二、什么是 ORM？

ORM（Object Relational Mapping，对象关系映射）是一种将程序中的对象与关系型数据库中的记录建立映射关系的技术。

##### 1. 原生 SQL 与 ORM 的区别

使用原生 SQL：

```python
cursor.execute(
    "SELECT id, name FROM agents WHERE id = %s",
    (1001,)
)

row = cursor.fetchone()
```

使用 ORM：

```python
agent = session.get(Agent, 1001)

print(agent.name)
```

ORM 自动将数据库记录转换为 Python 对象。



```mermaid
flowchart TD
    n1["Python PostgreSQL"]
    n2["Agent 类 agents 表"]
    n3["Agent 对象 一条数据记录"]
    n4["agent.name name 字段"]
    n5["agent.id id 字段"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



##### 2. ORM 解决什么问题？

主要解决四类问题：

- 对象与数据库记录之间的转换。
- SQL 语句的构建和参数绑定。
- 表之间关联关系的管理。
- 数据对象的生命周期与事务管理。

使用 ORM 后，可以通过操作 Python 对象完成数据库更新。

```python
agent = session.get(Agent, 1001)

agent.name = "ResearchAgent V2"

session.commit()
```

SQLAlchemy 会跟踪对象属性变化，并在适当时机生成 UPDATE 语句。

##### 3. SQLAlchemy Core 与 ORM 的区别

SQLAlchemy 实际上包含两个主要层次。

```mermaid
flowchart TD
    n1["SQLAlchemy"]
    n2["ORM"]
    n1 --> n2
    n3["Python对象映射"]
    n2 --> n3
    n4["对象关系管理"]
    n2 --> n4
    n5["Session"]
    n2 --> n5
    n6["Core"]
    n1 --> n6
    n7["SQL表达式构建"]
    n6 --> n7
    n8["Table / Column"]
    n6 --> n8
    n9["Engine / Connection"]
    n6 --> n9
    n10["数据库驱动"]
    n1 --> n10
    n11["PostgreSQL / MySQL"]
    n10 --> n11
```

Core 更接近 SQL，ORM 更接近 Python 对象。

**Core 写法：**

```python
from sqlalchemy import select

stmt = select(agents_table).where(
    agents_table.c.id == 1001
)

with engine.connect() as conn:
    result = conn.execute(stmt)
    print(result.fetchone())
```

**ORM 写法：**

```python
from sqlalchemy import select

stmt = select(Agent).where(
    Agent.id == 1001
)

agent = session.scalars(stmt).first()
```

| 对比维度 | SQLAlchemy Core | SQLAlchemy ORM |
|--------|--------|--------|
| 操作对象 | 表、字段、SQL 表达式 | Python 实体对象 |
| 主要入口 | Connection | Session |
| 对象状态跟踪 | 不提供 ORM 跟踪 | 支持 |
| 关联关系管理 | 手动构建 JOIN | 支持 relationship |
| 适合场景 | 批量操作、复杂 SQL | 日常业务开发 |

实际项目中，两者可以混合使用。

例如 AgentHub 的普通用户管理、Agent 配置管理使用 ORM；批量评测统计、复杂任务领取和数据导入可以使用 Core 或原生 SQL。

本阶段统一使用 **SQLAlchemy 2.0 风格**，主要使用 `select()`、`execute()` 和 `scalars()`，而不是旧版教程中常见的 `session.query()`。

#### 三、Engine、Connection、Session 的关系

这是 SQLAlchemy 最重要的三个概念，也是本阶段的核心。

##### 1. Engine

Engine 是 SQLAlchemy 与数据库交互的核心入口，负责组织数据库连接池、数据库方言和底层驱动。

```python
import os
from sqlalchemy import create_engine

engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_size=10,
    max_overflow=5,
    pool_pre_ping=True
)
```

数据库连接地址的基本格式：

```text
postgresql+psycopg://user:password@localhost:5432/agenthub
```



```mermaid
flowchart TD
    n1["postgresql 数据库类型"]
    n2["psycopg 数据库驱动"]
    n3["localhost 数据库地址"]
    n4["5432 数据库端口"]
    n5["agenthub 数据库名称"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



创建 Engine 时，通常不会立即建立全部数据库连接，而是在实际需要时建立连接。

Engine 一般在每个应用进程中长期复用。

##### 2. Connection

Connection 表示 SQLAlchemy 对一次数据库连接使用过程的封装。

```python
from sqlalchemy import text

with engine.connect() as conn:

    result = conn.execute(
        text("SELECT NOW()")
    )

    print(result.scalar_one())
```

如果需要执行带事务的写入，可以使用：

```python
with engine.begin() as conn:

    conn.execute(
        text("""
            UPDATE users
            SET quota = quota + :amount
            WHERE id = :user_id
        """),
        {
            "amount": 100,
            "user_id": 1
        }
    )
```

正常退出时自动提交，发生异常时自动回滚。

##### 3. Session

Session 是 SQLAlchemy ORM 的核心对象。

它主要负责：

- 管理 ORM 对象及其状态。
- 跟踪对象的属性修改。
- 管理数据库事务。
- 从 Engine 获取数据库连接。
- 在适当时机将对象变化转换为 SQL。

```python
from sqlalchemy.orm import Session

with Session(engine) as session:

    agent = session.get(Agent, 1001)

    agent.name = "New Agent"

    session.commit()
```

##### 4. sessionmaker：Session 工厂

实际开发中通常不会每次手动配置 Session，而是创建一个统一的 Session 工厂。

```python
from sqlalchemy.orm import sessionmaker

SessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False
)
```

使用：

```python
with SessionLocal() as session:
    agent = session.get(Agent, 1001)
```

##### 5. 三者的整体关系

```mermaid
flowchart TD
    n1["Engine（应用级）"]
    n2["Connection Pool"]
    n1 --> n2
    n3["数据库连接1"]
    n2 --> n3
    n4["数据库连接2"]
    n2 --> n4
    n5["数据库连接3"]
    n2 --> n5
    n6["Session Factory"]
    n1 --> n6
    n7["Session A（请求A）"]
    n6 --> n7
    n8["Session B（请求B）"]
    n6 --> n8
    n9["Session C（请求C）"]
    n6 --> n9
```

| 对象 | 生命周期 | 是否通常共享 |
|--------|--------|--------|
| Engine | 应用进程生命周期 | 是 |
| Connection Pool | 应用进程生命周期 | 是 |
| sessionmaker | 应用进程生命周期 | 是 |
| Session | 单次请求或工作单元 | 否 |
| Connection | 一次连接使用过程 | 否 |

Session 本身并不是物理数据库连接。它通常在实际需要执行数据库操作时，从 Engine 的连接池获取连接，并在事务结束后归还。[[Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html?utm_source=chatgpt.com); [Engine Configuration](https://docs.sqlalchemy.org/en/20/core/engines.html?utm_source=chatgpt.com)]

#### 四、SQLAlchemy Model：如何定义数据表？

使用 SQLAlchemy ORM 时，可以通过 Python 类描述数据库表结构。

##### 1. 定义 Base

```python
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass
```

Base 是所有 ORM 模型的共同基类，同时维护模型对应的数据库元数据信息。

##### 2. 定义 Agent 模型

```python
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Identity,
    String,
    DateTime,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
```

对应的数据库结构大致为：

```sql
CREATE TABLE agents (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY
        PRIMARY KEY,

    name VARCHAR(100) NOT NULL,

    status VARCHAR(20) NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);
```

##### 3. 常见字段定义参数

| 参数 | 作用 |
|--------|--------|
| primary_key=True | 主键 |
| nullable=False | 非空约束 |
| unique=True | 唯一约束 |
| index=True | 创建普通索引 |
| default | SQLAlchemy 执行插入时提供的默认值 |
| server_default | 数据库自身维护的默认值 |
| ForeignKey | 外键约束 |

其中 `default` 和 `server_default` 的区别非常实用。

```python
# SQLAlchemy提供默认值
status = mapped_column(default="pending")

# 数据库提供默认值
status = mapped_column(server_default="pending")
```

通过原生 SQL 或其他应用直接插入数据库时，数据库仍然能够提供 `server_default`，但不会自动执行 Python 端的 `default`。

##### 4. 定义联合索引与约束

```python
from sqlalchemy import Index, UniqueConstraint

class Agent(Base):
    __tablename__ = "agents"

    # 省略字段定义

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_tenant_agent_name"
        ),

        Index(
            "idx_agent_tenant_status",
            "tenant_id",
            "status"
        ),
    )
```

这样就能够将第二、第三阶段学习的数据库约束和索引直接映射到 Python 模型中。

##### 5. ForeignKey 与 relationship 的区别

例如一个 Agent 对应多个 AgentRun。

```python
from sqlalchemy import ForeignKey
from sqlalchemy.orm import relationship

class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True
    )

    runs: Mapped[list["AgentRun"]] = relationship(
        back_populates="agent"
    )

class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True
    )

    agent_id: Mapped[int] = mapped_column(
        ForeignKey("agents.id")
    )

    agent: Mapped["Agent"] = relationship(
        back_populates="runs"
    )
```

之后可以通过 Python 属性访问关联对象：

```python
agent.runs

run.agent
```

| 概念 | 作用层次 |
|--------|--------|
| ForeignKey | 数据库层，保证引用完整性 |
| relationship | ORM 层，管理对象之间的关系 |

数据库中的 `ON DELETE CASCADE` 与 ORM 的 `cascade` 也是不同层次的机制：前者由数据库执行，后者由 ORM 管理关联对象的操作行为。

#### 五、SQLAlchemy 的 CRUD 操作

下面统一使用 SQLAlchemy 2.0 ORM 语法。

##### 1. Create：插入记录

```python
with SessionLocal() as session:

    agent = Agent(
        name="ResearchAgent",
        status="active"
    )

    session.add(agent)
    session.commit()
```

批量添加对象：

```python
session.add_all([
    Agent(name="CodingAgent"),
    Agent(name="CustomerAgent")
])
```

##### 2. Read：查询记录

根据主键查询：

```python
agent = session.get(Agent, 1001)
```

根据条件查询：

```python
from sqlalchemy import select

stmt = select(Agent).where(
    Agent.status == "active"
)

agents = session.scalars(stmt).all()
```

分页查询：

```python
stmt = (
    select(Agent)
    .where(Agent.status == "active")
    .order_by(Agent.created_at.desc(), Agent.id.desc())
    .limit(20)
    .offset(0)
)

agents = session.scalars(stmt).all()
```

##### 3. execute、scalar、scalars 有什么区别？

这是初学 SQLAlchemy 时特别容易混淆的地方。

```python
stmt = select(Agent.id, Agent.name)
```

使用 execute：

```python
rows = session.execute(stmt).all()
```

得到类似：

```text
[(1, "Agent A"), (2, "Agent B")]
```

使用 scalars：

```python
values = session.scalars(stmt).all()
```

只提取每行的第一项：

```text
[1, 2]
```

如果查询完整 ORM 对象：

```python
agents = session.scalars(
    select(Agent)
).all()
```

就会得到 Agent 对象列表。

| 方法 | 作用 |
|--------|--------|
| execute() | 执行语句并获得 Result |
| scalars() | 提取每行的第一项或 ORM 实体 |
| scalar() | 获取第一行的第一项，没有结果时返回 None |
| scalar_one() | 要求恰好存在一个标量结果 |
| scalar_one_or_none() | 要求零个或一个结果 |
| all() | 获取全部结果 |
| first() | 获取第一条结果 |

##### 4. Update：修改记录

方式一：修改 ORM 对象。

```python
agent = session.get(Agent, 1001)

agent.name = "ResearchAgent V2"

session.commit()
```

方式二：直接执行 UPDATE。

```python
from sqlalchemy import update

stmt = (
    update(Agent)
    .where(Agent.id == 1001)
    .values(name="ResearchAgent V2")
)

session.execute(stmt)
session.commit()
```

对于批量更新、原子状态转换和计数器操作，直接构建 UPDATE 通常更合适。

##### 5. Delete：删除记录

```python
agent = session.get(Agent, 1001)

if agent is not None:
    session.delete(agent)
    session.commit()
```

批量删除：

```python
from sqlalchemy import delete

stmt = delete(Agent).where(
    Agent.status == "expired"
)

session.execute(stmt)
session.commit()
```

##### 6. 常用 SQL 与 ORM 对照

| SQL | SQLAlchemy 2.0 |
|--------|--------|
| SELECT | select() |
| WHERE | where() |
| ORDER BY | order_by() |
| GROUP BY | group_by() |
| HAVING | having() |
| JOIN | join() |
| LIMIT | limit() |
| INSERT | insert() / session.add() |
| UPDATE | update() |
| DELETE | delete() / session.delete() |
| COUNT | func.count() |

理解这些对应关系之后，复杂 ORM 查询实际上仍然是在构建 SQL。

#### 六、Session 的生命周期与事务管理

这是本阶段最值得深入理解的内容。

##### 1. add、flush、commit、refresh、rollback

假设执行：

```python
agent = Agent(name="ResearchAgent")

session.add(agent)
session.flush()
session.commit()
session.refresh(agent)
```

各个方法的含义如下：

| 方法 | 核心作用 |
|--------|--------|
| add() | 将对象加入 Session 管理 |
| flush() | 将待处理对象变化转换为 SQL 并发送给数据库 |
| commit() | 提交当前数据库事务 |
| rollback() | 回滚当前事务 |
| refresh() | 重新查询对象对应的数据库记录 |
| close() | 结束当前 Session 使用并释放相关资源 |

##### 2. flush 与 commit 的区别

```mermaid
flowchart TD
    n1["agent = Agent(...)"]
    n2["session.add(agent)"]
    n3["对象进入Session管理"]
    n4["session.flush()"]
    n5["INSERT已发送到PostgreSQL"]
    n6["事务尚未提交"]
    n7["session.commit()"]
    n8["数据库事务正式提交"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```

执行 `flush()` 后，可以获得数据库生成的主键等信息。

```python
agent = Agent(name="ResearchAgent")

session.add(agent)
session.flush()

print(agent.id)
```

但此时事务还没有提交，仍然可以回滚。

```python
session.rollback()
```

如果需要创建 Agent 之后立即创建与其关联的运行记录，可以这样做：

```python
with SessionLocal.begin() as session:

    agent = Agent(name="ResearchAgent")

    session.add(agent)
    session.flush()

    run = AgentRun(
        agent_id=agent.id
    )

    session.add(run)
```

整个事务正常退出时统一提交。

`commit()` 本身会先执行必要的 flush，再提交事务。

##### 3. Autoflush：自动刷新

SQLAlchemy 默认可能在执行 ORM 查询之前，将尚未同步的对象变化自动 flush 到数据库。

例如：

```python
agent = Agent(name="New Agent")

session.add(agent)

agents = session.scalars(
    select(Agent)
).all()
```

在执行 SELECT 之前，SQLAlchemy 可能先发送 INSERT，使查询能够看到当前事务中新添加的对象。

因此即使代码中没有显式调用 `flush()`，SQL 也可能已经被发送到数据库。

##### 4. Identity Map：身份映射

Session 会维护 ORM 对象与数据库主键之间的映射关系。

```python
a = session.get(Agent, 1)
b = session.get(Agent, 1)

print(a is b)
# 通常为 True
```

在同一个 Session 中，同一实体和主键通常对应同一个受管理的 Python 对象。

这样可以避免同一个数据库实体在内存中出现多个互相冲突的对象副本。

Identity Map 不是 Redis 那种跨请求查询缓存。普通的条件查询仍然可能向数据库发送 SQL。

##### 5. Unit of Work：工作单元

SQLAlchemy 会跟踪 Session 中对象的变化，在 flush 时统一生成必要的 SQL。

```python
agent.name = "New Name"
agent.status = "disabled"

session.add(new_run)
session.delete(old_config)

session.commit()
```



```mermaid
flowchart TD
    n1["Unit of Work"]
    n2["├ INSERT 新对象"]
    n3["├ UPDATE 已修改对象"]
    n4["├ DELETE 已删除对象"]
    n5["└ 根据关联关系组织执行顺序"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这就是 ORM 自动追踪对象变化的基础。

##### 6. ORM 对象的状态

| 状态 | 含义 |
|--------|--------|
| Transient | 刚创建的 Python 对象，未加入 Session |
| Pending | 已加入 Session，等待 INSERT |
| Persistent | 已具有数据库身份，由 Session 管理 |
| Deleted | 已进入删除状态 |
| Detached | 不再由当前 Session 管理 |

理解这些状态有助于定位对象未保存、Session 已关闭、延迟加载失败等问题。

SQLAlchemy 的 Session 会话管理主要建立在 Identity Map、Unit of Work 和事务生命周期之上。[[Data Manipulation with the ORM](https://docs.sqlalchemy.org/en/20/tutorial/orm_data_manipulation.html?utm_source=chatgpt.com); [State Management](https://docs.sqlalchemy.org/en/20/orm/session_state_management.html?utm_source=chatgpt.com); [Transactions and Connection Management](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html?utm_source=chatgpt.com)]

#### 七、如何正确处理事务异常？

##### 1. 手动管理事务

```python
with SessionLocal() as session:

    try:
        session.add(agent)
        session.add(run)

        session.commit()

    except Exception:
        session.rollback()
        raise
```

如果数据库操作失败，需要回滚事务，再继续使用 Session。

例如 PostgreSQL 中某条 SQL 违反唯一约束后，当前事务通常进入失败状态，不能直接继续执行普通 SQL。

##### 2. 使用事务上下文管理器

更简洁的写法：

```python
with SessionLocal.begin() as session:

    session.add(agent)
    session.add(run)
```

行为：



```mermaid
flowchart TD
    n1["进入上下文 创建Session和事务"]
    n2["正常退出 commit"]
    n3["发生异常 rollback"]
    n4["最后 close"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



也可以在已有 Session 上显式开启事务：

```python
with session.begin():

    session.add(agent)
    session.add(run)
```

这要求当前 Session 尚未开启其他事务。

##### 3. SAVEPOINT 与嵌套事务

SQLAlchemy 可以通过 `begin_nested()` 创建数据库保存点。

```python
with SessionLocal.begin() as session:

    session.add(agent)

    try:
        with session.begin_nested():
            session.add(optional_config)

    except SomeExpectedError:
        pass
```

如果保存点中的操作失败，可以回滚局部操作，同时保留外层事务。

这种方式适合批量数据导入过程中处理可独立跳过的冲突记录。

#### 八、同步数据库访问与异步数据库访问

结合之前学习的 Python asyncio，需要理解数据库访问中的同步与异步。

##### 1. 同步数据库访问

```python
def get_agent(agent_id):

    with SessionLocal() as session:
        agent = session.get(Agent, agent_id)

        return agent.name
```

执行数据库查询时，当前线程需要等待数据库返回结果。

##### 2. 异步数据库访问

SQLAlchemy 提供 AsyncEngine 和 AsyncSession。

安装相关依赖：

```bash
pip install sqlalchemy asyncpg
```

创建异步 Engine：

```python
import os

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker
)

engine = create_async_engine(
    os.environ["DATABASE_URL"],
    pool_size=10,
    max_overflow=5,
    pool_pre_ping=True
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False
)
```

此时连接地址采用：

```text
postgresql+asyncpg://user:password@localhost:5432/agenthub
```

执行异步查询：

```python
from sqlalchemy import select

async def get_agents():

    async with AsyncSessionLocal() as session:

        result = await session.scalars(
            select(Agent)
        )

        return result.all()
```

异步插入：

```python
async def create_agent(name):

    async with AsyncSessionLocal.begin() as session:

        agent = Agent(name=name)

        session.add(agent)

        await session.flush()

        return agent.id
```

##### 3. 哪些方法需要 await？

| 操作 | 异步写法 |
|--------|--------|
| 添加对象 | session.add() |
| 主键查询 | await session.get() |
| 执行 SQL | await session.execute() |
| 查询实体 | await session.scalars() |
| 同步对象变化 | await session.flush() |
| 提交事务 | await session.commit() |
| 回滚事务 | await session.rollback() |
| 重新读取 | await session.refresh() |

`session.add()` 只是将对象加入 Session 管理，不需要立即进行网络 I/O，因此不需要 await。

##### 4. 异步数据库访问的优势



```mermaid
flowchart TD
    n1["同步模式："]
    n2["线程A 查询数据库 阻塞等待 获得结果"]
    n3["异步模式："]
    n4["协程A 查询数据库 await等待"]
    n5["执行协程B"]
    n6["执行协程C"]
    n7["数据库返回结果"]
    n8["恢复协程A"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



异步数据库访问可以提高应用在 I/O 等待期间的资源利用率。

它主要提高的是应用并发处理能力。单条 SQL 的执行速度仍然取决于数据库索引、执行计划、锁竞争和服务器资源。

##### 5. AsyncSession 能否被多个协程共享？

不应该将同一个 AsyncSession 同时交给多个并发协程使用。

不合理的方式：

```python
await asyncio.gather(
    query_a(session),
    query_b(session),
    query_c(session)
)
```

更合理的方式：

```python
async def query_agent(agent_id):

    async with AsyncSessionLocal() as session:

        agent = await session.get(Agent, agent_id)

        return agent.name if agent else None

results = await asyncio.gather(
    query_agent(1),
    query_agent(2),
    query_agent(3)
)
```

每个并发任务拥有独立的 Session，因为 Session 内部维护着事务状态、数据库连接和 ORM 对象状态。

SQLAlchemy 推荐的并发模型是：



同步：每个并发线程使用独立Session

异步：每个并发任务使用独立AsyncSession



如果多个操作需要共同提交或回滚，则应使用同一个事务并依次执行，不能简单拆成多个独立 Session。[[Asynchronous I/O (asyncio)](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html?utm_source=chatgpt.com); [Error Messages](https://docs.sqlalchemy.org/en/20/errors.html?utm_source=chatgpt.com)]

#### 九、FastAPI 与 SQLAlchemy 集成

这是一个值得熟练掌握的实际开发方案。

##### 1. 创建数据库模块

`database.py`：

```python
import os

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker
)

engine = create_async_engine(
    os.environ["DATABASE_URL"],
    pool_size=10,
    max_overflow=5,
    pool_pre_ping=True
)

SessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False
)

async def get_db():

    async with SessionLocal() as session:
        yield session
```

`get_db()` 是一个数据库依赖函数，用于为请求提供 Session。

##### 2. FastAPI 依赖注入

```python
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

app = FastAPI()

DBSession = Annotated[
    AsyncSession,
    Depends(get_db)
]

@app.get("/agents/{agent_id}")
async def get_agent(
    agent_id: int,
    db: DBSession
):

    agent = await db.get(Agent, agent_id)

    if agent is None:
        raise HTTPException(
            status_code=404,
            detail="Agent not found"
        )

    return {
        "id": agent.id,
        "name": agent.name
    }
```

请求生命周期：

```mermaid
flowchart TD
    n1["HTTP Request"]
    n2["Depends(get_db)"]
    n3["创建AsyncSession"]
    n4["执行数据库操作"]
    n5["返回结果"]
    n6["依赖函数清理Session"]
    n7["归还数据库连接"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```

FastAPI 通过带 yield 的依赖函数管理 Session 的创建与清理。[[Dependencies with yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/?utm_source=chatgpt.com)]

##### 3. 创建数据的接口

结合 Pydantic：

```python
from pydantic import BaseModel, Field

class AgentCreate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=100
    )

class AgentRead(BaseModel):

    id: int
    name: str
```

编写创建接口：

```python
@app.post(
    "/agents",
    response_model=AgentRead,
    status_code=201
)
async def create_agent(
    data: AgentCreate,
    db: DBSession
):

    async with db.begin():

        agent = Agent(name=data.name)

        db.add(agent)

        await db.flush()

        result = AgentRead(
            id=agent.id,
            name=agent.name
        )

    return result
```

这里在返回响应之前已经完成事务提交。

##### 4. Pydantic Model 与 ORM Model 的区别

这两个 Model 经常同时出现在 Python 后端项目中。

| 对比维度 | Pydantic Model | SQLAlchemy Model |
|--------|--------|--------|
| 主要用途 | 数据校验与序列化 | 数据库对象映射 |
| 对应对象 | API 请求和响应 | 数据库表 |
| 是否直接操作数据库 | 否 | 通过 Session 操作 |
| 字段定义 | Field | mapped_column |
| 常见名称 | Schema、DTO | Entity、ORM Model |

例如：

```mermaid
flowchart TD
    n1["AgentCreate"]
    n2["用户创建Agent时提交的字段"]
    n1 --> n2
    n3["Agent"]
    n4["数据库中的完整Agent实体"]
    n3 --> n4
    n5["AgentRead"]
    n6["API允许向客户端返回的字段"]
    n5 --> n6
```

三者可以拥有不同的字段。

数据库中可能包含内部配置、密钥引用、权限策略和审计信息，但对外 API 只需要返回用户可以访问的部分。

##### 5. FastAPI 的同步与异步选型

| 接口类型 | 数据库访问方式 |
|--------|--------|
| def | 同步 Session |
| async def | AsyncSession |
| 后台 Worker | 根据任务执行模型选择 |

普通同步数据库操作放在 `async def` 中直接执行，会阻塞事件循环，因此异步接口通常配合异步驱动。

##### 6. Agent 流式响应与数据库 Session

Agent 项目经常使用 SSE 或 StreamingResponse 实现流式输出。

```mermaid
flowchart TD
    n1["读取Agent配置"]
    n2["结束数据库访问"]
    n3["调用LLM"]
    n4["持续流式输出Token"]
    n5["独立短事务保存最终结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

不要在整个模型流式生成过程中持续占用数据库事务和连接。

后台任务也应创建自己的 Session，而不是长期使用已经结束的 HTTP 请求所创建的 Session。

#### 十、数据库连接池（Connection Pool）

连接池是实际 Python 后端开发中的重要性能组件。

##### 1. 为什么需要连接池？

如果每次请求都重新建立数据库连接：

```mermaid
flowchart TD
    n1["HTTP请求"]
    n2["建立TCP连接"]
    n3["数据库身份认证"]
    n4["执行SQL"]
    n5["关闭连接"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

大量请求会产生重复的连接建立和认证开销。

连接池通过预留和复用数据库连接，降低这种成本。

| Connection 1 |
|---|
| Connection 2 |
| Connection 3 |


##### 2. SQLAlchemy 连接池参数

```python
engine = create_async_engine(
    DATABASE_URL,

    pool_size=10,
    max_overflow=5,
    pool_timeout=10,
    pool_recycle=1800,
    pool_pre_ping=True
)
```

| 参数 | 含义 |
|--------|--------|
| pool_size | 连接池常规容量 |
| max_overflow | 高峰期允许额外建立的连接数 |
| pool_timeout | 等待可用连接的最长时间 |
| pool_recycle | 连接超过指定使用期限后，在再次取用时进行回收替换 |
| pool_pre_ping | 取用连接时检查连接是否仍然可用 |

上述配置允许单个 Engine 同时使用最多 15 个连接。

连接一般按需创建。Session 释放连接时，常规连接会归还连接池供其他任务使用。[[Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html?utm_source=chatgpt.com); [Engine Configuration](https://docs.sqlalchemy.org/en/20/core/engines.html?highlight=database&utm_source=chatgpt.com)]

##### 3. 多 Worker 的连接数量

假设 FastAPI 配置为：

```bash
uvicorn main:app --workers 4
```

每个 Worker 拥有独立 Engine：

```text
Worker 1：10 + 5 = 15

Worker 2：10 + 5 = 15

Worker 3：10 + 5 = 15

Worker 4：10 + 5 = 15
```

数据库最大潜在连接数：

$$
4\times(10+5)=60
$$

如果还有 Celery Worker、评测服务和其他后台进程，需要将它们的连接池容量一同计算。

##### 4. 连接池耗尽怎么办？

假设连接池最大支持 15 个连接，但有 100 个并发任务需要访问数据库。



```mermaid
flowchart TD
    n1["前15个任务 获取连接"]
    n2["剩余85个任务 等待连接释放"]
    n3["超过pool_timeout 连接池超时异常"]
    n1 --> n2
    n2 --> n3
```



常见原因及处理方式：

| 原因 | 解决方案 |
|--------|--------|
| Session 没有关闭 | 使用上下文管理器 |
| 数据库事务过长 | 缩短事务范围 |
| SQL 执行缓慢 | 优化索引与执行计划 |
| 锁等待严重 | 优化并发控制 |
| 请求并发过高 | 限流、并发限制 |
| 连接池容量不足 | 根据实际资源调整 |

连接池并不是越大越好。数据库的 CPU、内存、锁竞争和连接处理能力都是有限的。

##### 5. PgBouncer 是什么？

PgBouncer 是 PostgreSQL 专用的轻量级连接池代理。

```mermaid
flowchart TD
    n1["多个FastAPI实例"]
    n2["多个Celery Worker"]
    n3["PgBouncer"]
    n4["有限数量的数据库连接"]
    n5["PostgreSQL"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

| 技术 | 连接池所在位置 |
|--------|--------|
| SQLAlchemy Pool | 应用进程内部 |
| PgBouncer | 应用与数据库之间的独立代理 |

PgBouncer 主要有 Session Pooling、Transaction Pooling 和 Statement Pooling 等模式。

其中 Transaction Pooling 可以在事务结束后释放后端数据库连接，供其他客户端使用，提高连接复用效率。

对于个人项目，优先掌握 SQLAlchemy 自带的连接池即可。大规模多实例部署时再考虑 PgBouncer。

#### 十一、Alembic：数据库迁移

这是实际项目开发中必不可少的工具。

##### 1. 什么是数据库迁移？

假设 AgentHub 的数据库经历了三个版本：

```text
V1
agents表
├── id
└── name

V2
├── id
├── name
└── status

V3
├── id
├── name
├── status
└── tenant_id
```

项目迭代过程中，需要修改已经存在的数据库表结构，同时保留原有业务数据。

这个过程称为 Migration（数据库迁移）。

##### 2. 为什么不能只修改 ORM Model？

例如修改 Python 模型：

```python
class Agent(Base):

    # 原来的字段...

    tenant_id: Mapped[int] = mapped_column(
        BigInteger
    )
```

Python 模型修改后，数据库中的表不会自动增加字段。

需要执行：

```sql
ALTER TABLE agents
ADD COLUMN tenant_id BIGINT;
```

Alembic 就是负责管理这些数据库结构变化的工具。

##### 3. Alembic 的基本使用

安装：

```bash
pip install alembic
```

初始化异步项目的迁移环境：

```bash
alembic init -t async alembic
```

目录结构：

```mermaid
flowchart TD
    n1["project/"]
    n2["app/"]
    n1 --> n2
    n3["models/"]
    n2 --> n3
    n4["database.py"]
    n2 --> n4
    n5["alembic/"]
    n1 --> n5
    n6["env.py"]
    n5 --> n6
    n7["versions/"]
    n5 --> n7
    n8["alembic.ini"]
    n1 --> n8
```

在 `env.py` 中配置数据库连接以及 Model 元数据：

```python
from app.models import Base

target_metadata = Base.metadata
```

还需要确保所有 ORM 模型已经正确导入。

自动生成迁移脚本：

```bash
alembic revision --autogenerate -m "add tenant id"
```

执行迁移：

```bash
alembic upgrade head
```

##### 4. 迁移文件是什么样的？

```python
from alembic import op
import sqlalchemy as sa

revision = "abc123"
down_revision = "abc122"

def upgrade():

    op.add_column(
        "agents",
        sa.Column(
            "tenant_id",
            sa.BigInteger(),
            nullable=True
        )
    )

def downgrade():

    op.drop_column(
        "agents",
        "tenant_id"
    )
```

| 函数 | 作用 |
|--------|--------|
| upgrade() | 向新数据库版本迁移 |
| downgrade() | 向旧数据库版本迁移 |

Alembic 通过 revision 以及 down_revision 维护迁移版本之间的依赖关系。



```mermaid
flowchart TD
    n1["Initial Revision 001 Revision 002 Revision 003"]
    n2["HEAD"]
    n1 --> n2
```



数据库中的 `alembic_version` 表用于记录当前迁移版本。

##### 5. 常用 Alembic 命令

| 命令 | 作用 |
|--------|--------|
| alembic current | 查看数据库当前版本 |
| alembic history | 查看迁移历史 |
| alembic heads | 查看当前迁移头节点 |
| alembic revision --autogenerate | 生成迁移文件 |
| alembic upgrade head | 升级至最新版本 |
| alembic downgrade -1 | 执行上一版本的降级脚本 |
| alembic check | 检查模型变化是否会生成新的迁移操作 |

##### 6. create_all 与 Alembic 的区别

```python
Base.metadata.create_all(engine)
```

`create_all()` 主要负责创建不存在的表及相关对象，不负责完整维护已有数据库结构的演进。

| 对比 | create_all | Alembic |
|--------|--------|--------|
| 创建新表 | 支持 | 支持 |
| 修改已有字段 | 不负责 | 支持 |
| 增删字段 | 不负责 | 支持 |
| 版本管理 | 无 | 支持 |
| 数据迁移 | 不负责 | 可编写 |
| 典型用途 | 测试、初始化 | 正式项目迭代 |

##### 7. 生产环境迁移：Expand and Contract

例如给已经存在 100 万条记录的表增加一个 NOT NULL 字段。

直接增加非空字段可能因为旧数据没有对应值而失败，某些结构修改还可能产生较长的锁等待。

可以拆分为多个阶段：

```mermaid
flowchart TD
    n1["第一步：新增允许NULL的字段"]
    n2["第二步：部署兼容新旧结构的代码"]
    n3["第三步：分批回填历史数据"]
    n4["第四步：验证数据完整性"]
    n5["第五步：增加NOT NULL约束"]
    n6["第六步：清理旧字段或旧逻辑"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```

这种渐进式迁移方式称为 Expand and Contract（扩展与收缩）。

Alembic 的 autogenerate 主要用于生成候选迁移脚本。字段重命名、数据回填、部分约束修改等操作仍然需要人工检查和补充。降级脚本也不会自动恢复已经丢失的数据。[[Auto Generating Migrations](https://alembic.sqlalchemy.org/en/latest/autogenerate.html?utm_source=chatgpt.com)]

#### 十二、N+1 查询问题、懒加载与预加载

这是 ORM 面试中最常见的性能问题。

##### 1. 什么是 N+1 查询？

假设需要查询 100 个 Agent，以及每个 Agent 对应的运行记录。

```python
agents = session.scalars(
    select(Agent)
).all()

for agent in agents:

    print(agent.runs)
```

如果 `runs` 使用普通懒加载策略，就可能产生：

```text
第一次SQL：

SELECT * FROM agents;

之后逐个查询：

SELECT * FROM agent_runs WHERE agent_id = 1;

SELECT * FROM agent_runs WHERE agent_id = 2;

...

SELECT * FROM agent_runs WHERE agent_id = 100;
```

总查询次数：

$$
1+100=101
$$

这就是 N+1 查询问题。

它的主要开销来自大量额外的数据库查询和网络往返。

##### 2. Lazy Loading：懒加载

懒加载指只有真正访问关联对象时，才发送数据库查询。

```python
agent = session.get(Agent, 1)

# 访问时才加载关联记录
runs = agent.runs
```

优点是按需获取数据，缺点是循环访问关联属性时容易产生 N+1 查询。

##### 3. selectinload：批量预加载

```python
from sqlalchemy.orm import selectinload

stmt = select(Agent).options(
    selectinload(Agent.runs)
)

agents = session.scalars(stmt).all()
```

通常执行：

```sql
SELECT * FROM agents;
```

再批量查询关联数据：

```sql
SELECT *
FROM agent_runs
WHERE agent_id IN (1, 2, 3, ...);
```

原本 101 次查询可以减少到约 2 次，较大的结果集可能分批执行关联查询。

这种方式特别适合一对多集合的加载。

##### 4. joinedload：连接预加载

```python
from sqlalchemy.orm import joinedload

stmt = select(Agent).options(
    joinedload(Agent.runs)
)

agents = session.scalars(stmt).unique().all()
```

通过 JOIN 在同一条 SQL 中加载关联数据。

对于一对多、多对多集合，JOIN 可能产生重复的父记录，因此需要 `unique()` 对 ORM 实体进行去重。

##### 5. 三种加载方式对比

| 策略 | SQL 执行方式 | 适合场景 |
|--------|--------|--------|
| lazy loading | 访问时单独查询 | 关联对象很少被访问 |
| selectinload | 使用 IN 批量加载 | 一对多集合 |
| joinedload | 使用 JOIN 同时加载 | 多对一、较小的关联集合 |

SQLAlchemy 还提供 `raiseload()`，可以在发生不希望出现的关系懒加载时直接抛出异常。[[Relationship Loading Techniques](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html?utm_source=chatgpt.com); [Relationships API](https://docs.sqlalchemy.org/en/20/orm/relationship_api.html?utm_source=chatgpt.com)]

##### 6. 异步 ORM 中的 MissingGreenlet

在异步 SQLAlchemy 中，访问尚未加载的关系属性：

```python
agent.runs
```

可能触发隐式数据库 I/O。

由于普通属性访问没有显式 await，就可能出现 `MissingGreenlet` 等异常。

常见解决方案：

```python
stmt = select(Agent).options(
    selectinload(Agent.runs)
)

agents = (await session.scalars(stmt)).all()
```

同时在 AsyncSession 中常设置：

```python
expire_on_commit=False
```

避免提交事务后，已加载的普通属性因为自动失效而在访问时触发隐式查询。

这只改变对象的过期策略。如果需要获得数据库中的最新值，可以显式使用 `refresh()`。[[Asynchronous I/O (asyncio)](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html?utm_source=chatgpt.com); [Asynchronous I/O (asyncio)](https://docs.sqlalchemy.org/en/14/orm/extensions/asyncio.html?utm_source=chatgpt.com)]

#### 十三、SQL 注入与参数化查询

SQL 注入是后端开发必须掌握的安全知识。

##### 1. 什么是 SQL 注入？

SQL 注入指用户输入被直接拼接到 SQL 结构中，使输入内容能够改变原本的查询逻辑。

错误写法：

```python
sql = f"""
SELECT *
FROM users
WHERE email = '{email}'
"""

session.execute(text(sql))
```

这里将用户提供的 email 直接拼接进 SQL。

##### 2. 参数化查询

正确写法：

```python
from sqlalchemy import text

stmt = text("""
    SELECT *
    FROM users
    WHERE email = :email
""")

result = session.execute(
    stmt,
    {"email": email}
)
```

核心思想：



SQL语句结构

与

用户提供的参数值

分离处理



ORM 查询同样可以自动进行参数绑定：

```python
stmt = select(User).where(
    User.email == email
)
```

##### 3. 动态排序字段如何处理？

参数绑定主要用于数据值，表名、列名、排序方向等 SQL 结构通常需要通过白名单控制。

```python
allowed_columns = {
    "created_at": Agent.created_at,
    "name": Agent.name
}

column = allowed_columns.get(sort_by)

if column is None:
    raise ValueError("Invalid sort field")

stmt = select(Agent).order_by(
    column.desc()
)
```

对于 Agent 系统中能够生成 SQL 的工具，还需要结合只读数据库角色、Schema 访问限制、执行超时、返回行数限制和工具权限控制。

这与 AgentHub 的工具派发层策略执行机制属于同一种安全设计思想：在真实操作执行之前，由可信系统强制实施访问规则。

#### 十四、SQLAlchemy 中的 JSONB 与 PostgreSQL 特色功能

前面学习过 PostgreSQL JSONB、UPSERT 和原子条件更新，现在将这些功能映射到 Python。

##### 1. JSONB 字段

```python
from sqlalchemy.dialects.postgresql import JSONB

class ToolCall(Base):

    __tablename__ = "tool_calls"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    arguments: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )
```

保存数据：

```python
call = ToolCall(
    arguments={
        "query": "Redis",
        "top_k": 10
    }
)

session.add(call)
session.commit()
```

查询 JSONB：

```python
stmt = select(ToolCall).where(
    ToolCall.arguments.contains(
        {"top_k": 10}
    )
)
```

##### 2. JSONB 原地修改问题

以下修改可能不会被普通 JSONB ORM 属性自动识别：

```python
call.arguments["top_k"] = 20
```

一种简单的解决方案是重新赋值：

```python
call.arguments = {
    **call.arguments,
    "top_k": 20
}
```

也可以使用 MutableDict：

```python
from sqlalchemy.ext.mutable import MutableDict

arguments: Mapped[dict] = mapped_column(
    MutableDict.as_mutable(JSONB)
)
```

MutableDict 可以跟踪字典顶层的原地修改。对于嵌套对象的深层修改，还需要额外的变更跟踪或重新赋值。[[PostgreSQL](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html?utm_source=chatgpt.com); [Mutation Tracking](https://docs.sqlalchemy.org/en/20/orm/extensions/mutable.html?utm_source=chatgpt.com)]

##### 3. PostgreSQL UPSERT

```python
from sqlalchemy.dialects.postgresql import insert

stmt = insert(TaskRequest).values(
    tenant_id=1001,
    idempotency_key="request_001",
    status="pending"
)

stmt = stmt.on_conflict_do_nothing(
    index_elements=[
        "tenant_id",
        "idempotency_key"
    ]
).returning(TaskRequest.id)

result = await session.execute(stmt)

task_id = result.scalar_one_or_none()
```

对应 SQL：

```sql
INSERT INTO task_requests (...)
VALUES (...)
ON CONFLICT (tenant_id, idempotency_key)
DO NOTHING
RETURNING id;
```

这需要数据库中已经建立对应的唯一约束或可匹配的唯一索引。

##### 4. 原子条件更新

多个 Worker 竞争任务：

```python
from sqlalchemy import update

stmt = (
    update(AgentRun)

    .where(
        AgentRun.id == run_id,
        AgentRun.status == "pending"
    )

    .values(
        status="running",
        worker_id=worker_id
    )

    .returning(AgentRun.id)
)

result = await session.execute(stmt)

claimed_id = result.scalar_one_or_none()
```

如果 `claimed_id` 不为空，表示成功更新；事务提交后才完成本次领取操作。

##### 5. SELECT FOR UPDATE SKIP LOCKED

```python
stmt = (
    select(AgentRun)
    .where(AgentRun.status == "pending")
    .order_by(AgentRun.created_at, AgentRun.id)
    .limit(1)
    .with_for_update(skip_locked=True)
)

async with session.begin():

    run = await session.scalar(stmt)

    if run is not None:

        run.status = "running"
        run.worker_id = worker_id
```

对应上一阶段学习的并发任务领取机制。

### 第二部分：项目工程架构

#### 十五、Repository、Service、Router 分层

实际项目通常不会将所有数据库逻辑直接放在 FastAPI 路由函数中。

一种典型的后端目录结构：

```mermaid
flowchart TD
    n1["app/"]
    n2["api/"]
    n1 --> n2
    n3["agents.py          # HTTP接口"]
    n2 --> n3
    n4["schemas/"]
    n1 --> n4
    n5["agent.py           # Pydantic模型"]
    n4 --> n5
    n6["models/"]
    n1 --> n6
    n7["agent.py           # SQLAlchemy模型"]
    n6 --> n7
    n8["repositories/"]
    n1 --> n8
    n9["agent.py           # 数据访问"]
    n8 --> n9
    n10["services/"]
    n1 --> n10
    n11["agent.py           # 业务逻辑"]
    n10 --> n11
    n12["workers/"]
    n1 --> n12
    n13["evaluation.py      # 后台任务"]
    n12 --> n13
    n14["database.py            # Engine和Session"]
    n1 --> n14
    n15["alembic/"]
    n16["versions/              # 数据库迁移"]
    n15 --> n16
```

各层职责：

| 层次 | 核心职责 |
|--------|--------|
| Router | HTTP 接口、参数接收、响应 |
| Schema | 输入校验、输出序列化 |
| Service | 业务规则、流程编排、事务边界 |
| Repository | 数据查询、写入操作 |
| Model | 数据表与对象映射 |
| Worker | 后台任务执行 |

##### 1. Repository：数据访问层

```python
class AgentRepository:

    def __init__(self, session):
        self.session = session

    async def get_by_id(self, agent_id):

        return await self.session.get(
            Agent, agent_id
        )

    def create(self, name):

        agent = Agent(name=name)

        self.session.add(agent)

        return agent
```

Repository 主要负责如何查询和保存数据。

##### 2. Service：业务逻辑层

```python
class AgentService:

    def __init__(self, session):

        self.session = session

        self.repo = AgentRepository(session)

    async def create_agent(self, name):

        async with self.session.begin():

            agent = self.repo.create(name)

            await self.session.flush()

            result = AgentRead(
                id=agent.id,
                name=agent.name
            )

        return result
```

Service 管理业务流程和事务边界。

##### 3. Router：接口层

```python
@app.post("/agents")
async def create_agent(
    data: AgentCreate,
    db: DBSession
):

    service = AgentService(db)

    return await service.create_agent(
        data.name
    )
```

Router 只需要接收请求并调用业务服务。

##### 4. 为什么 Repository 通常不应该随意 commit？

假设创建 Agent 时需要三个数据操作：



```mermaid
flowchart TD
    n1["创建Agent"]
    n2["创建默认配置"]
    n3["创建工具关联"]
    n1 --> n2
    n2 --> n3
```



如果每个 Repository 方法都自动 commit：

```mermaid
flowchart TD
    n1["AgentRepository.create()"]
    n2["COMMIT成功"]
    n1 --> n2
    n3["ConfigRepository.create()"]
    n4["COMMIT成功"]
    n3 --> n4
    n5["ToolRepository.create()"]
    n6["执行失败"]
    n5 --> n6
```

最终会出现部分业务数据已经提交、部分尚未完成的情况。

更合理的方式是由 Service 统一管理：

```python
async with session.begin():

    agent = agent_repo.create(name)

    await session.flush()

    config_repo.create(agent.id)

    tool_repo.bind_default_tools(agent.id)
```



```mermaid
flowchart TD
    n1["Service统一开启事务"]
    n2["├ Repository A"]
    n3["├ Repository B"]
    n4["└ Repository C"]
    n5["统一COMMIT / ROLLBACK"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这是 Repository 与 Service 分层中最重要的设计原则之一。

#### 十六、结合 AgentHub：可靠的数据库事务边界

AgentHub 涉及模型调用、工具调用、审批、证据核验和评测任务，这些操作往往具有较长的执行时间。

##### 1. 推荐的 Agent 执行流程

```text
事务1：创建任务
├── 保存请求参数
├── 登记幂等键
├── 创建AgentRun
└── 创建Outbox事件

        COMMIT
           │
           ▼

事务2：Worker领取
├── 原子更新任务状态
├── 设置执行租约
└── 获取Fencing Token

        COMMIT
           │
           ▼

外部任务执行
├── LLM推理
├── 工具调用
├── 结果核验
└── Redis更新实时进度

           │
           ▼

事务3：保存结果
├── 校验执行资格
├── 保存工具调用证据
├── 保存评分结果
└── 更新任务最终状态

        COMMIT
```

这套方案将耗时的外部 I/O 放在数据库事务之外。

同时，在最终结果写入时，通过状态条件、租约和 Fencing Token 保证执行资格有效。

##### 2. 事务失败后的重试

PostgreSQL 并发操作中常见的 SQLSTATE：

| 错误码 | 含义 | 处理方式 |
|--------|--------|--------|
| 23505 | 唯一约束冲突 | 幂等查询或返回业务冲突 |
| 23503 | 外键约束冲突 | 检查业务关联 |
| 40001 | 序列化失败 | 回滚并重试整个事务 |
| 40P01 | 死锁 | 回滚并有限重试 |
| 55P03 | 无法获取锁 | 等待、重试或返回冲突 |
| 57014 | 查询被取消 | 检查超时或取消原因 |

SQLAlchemy 通常将底层数据库异常包装为相应的异常类型，例如：

```python
from sqlalchemy.exc import (
    IntegrityError,
    OperationalError,
    DBAPIError
)
```

对于数据库提交阶段连接断开等情况，还可能出现提交结果未知的问题。

如果操作具有业务幂等键，可以重新连接数据库查询已有记录，确认事务是否已经提交，再决定是否重试。

这与之前学习的 Agent 工具执行 UNKNOWN 状态属于同一种故障恢复问题。

#### 十七、数据库工程开发中常见的错误

下面这些问题值得在自己的项目中重点检查。

| 常见问题 | 正确设计 |
|--------|--------|
| 每次请求创建 Engine | 每个进程长期复用 Engine |
| 全局共享一个 Session | 每个请求或工作单元独立 Session |
| 异步接口直接执行阻塞 SQL | 使用异步驱动或合理线程调度 |
| Repository 随意 commit | Service 统一管理事务边界 |
| 发生数据库异常后继续查询 | 回滚后再继续使用 Session |
| 事务内调用长时间 LLM API | 使用多个短事务 |
| 循环访问 ORM 关系属性 | selectinload 等批量预加载 |
| 修改 Model 后直接部署 | 配套 Alembic 迁移 |
| SQL 直接拼接用户输入 | 参数绑定 |
| JSONB 原地修改未保存 | 重新赋值或 MutableDict |
| 多个协程共享 AsyncSession | 每个并发任务独立 Session |
| 连接池不断增大 | 先排查慢查询、长事务和连接泄漏 |
| 将 ORM 对象直接传给后台任务 | 传递业务 ID，Worker 独立查询 |

对于 AgentHub 和 Interview-Forge，这些内容比掌握大量冷门 ORM API 更有实际价值。

本章使用的是结合项目业务抽象出的参考代码，并非对现有仓库数据库访问层的实际审计。

### 第三部分：高频面试题与结构化回答

#### Q1. 什么是 ORM？有什么优缺点？

ORM 是对象关系映射技术，通过建立程序对象与关系型数据库表之间的映射，使开发者可以使用对象操作完成数据库访问。

其主要优势是减少重复 SQL 编写，统一数据模型、对象关系和事务管理，提高开发效率。

其代价是增加了一层抽象，复杂查询可能不够直观，并且容易产生 N+1 查询、隐式加载和不必要的数据读取等性能问题。

实际开发中通常使用 ORM 完成常规业务操作，对于复杂统计和批量操作可以结合原生 SQL 或 SQLAlchemy Core。

#### Q2. SQLAlchemy Core 和 ORM 有什么区别？

SQLAlchemy Core 主要提供 SQL 表达式构建、数据库连接和执行能力，直接面向表、字段和 SQL 操作。

ORM 建立在 Core 之上，进一步提供 Python 对象映射、关联关系管理、对象状态跟踪和工作单元机制。

Core 更适合批量操作和复杂 SQL，ORM 更适合业务实体管理和常规 CRUD，两者可以在同一个项目中混合使用。

#### Q3. Engine、Connection 和 Session 有什么区别？

Engine 是数据库访问的核心入口，负责组织数据库驱动、方言和连接池，通常在应用进程中长期复用。

Connection 表示一次数据库连接使用过程，负责执行 SQL 和处理底层事务。

Session 是 ORM 层的工作单元，负责管理对象状态、跟踪对象变化和控制数据库事务，并通过 Engine 获取数据库连接。

因此 Engine 属于应用级资源，而 Session 通常属于单次请求或业务工作单元。

#### Q4. SQLAlchemy 的 flush 和 commit 有什么区别？

flush 用于将 Session 中待处理的对象变化转换为 INSERT、UPDATE、DELETE 等 SQL，并发送给数据库。

此时修改仍然属于当前事务，可以继续执行其他操作，也可以回滚。

commit 则用于正式提交事务，并且在提交之前会执行必要的 flush。

因此 flush 主要解决 ORM 对象与数据库事务内状态的同步问题，commit 解决事务的最终提交问题。

#### Q5. refresh 和 expire 有什么区别？

refresh 会使对象的指定属性失效，并立即查询数据库重新加载数据。

expire 则主要标记对象属性已经失效，通常在后续访问时再进行加载。

两者都用于管理 ORM 对象与数据库之间的状态同步。

在异步 SQLAlchemy 中，通常优先使用显式 refresh 和适当的预加载策略，避免属性访问时触发隐式 I/O。

#### Q6. 什么是 Identity Map 和 Unit of Work？

Identity Map 用于管理数据库主键与 Python ORM 对象之间的映射关系，使同一个 Session 中的同一数据库实体通常对应同一个受管理对象。

Unit of Work 用于跟踪对象的新增、修改和删除，并在 flush 时统一生成必要的 SQL。

两者共同构成 ORM 对象生命周期管理和自动持久化机制。

#### Q7. 为什么 Session 不能被多个线程或协程同时共享？

因为 Session 是一个具有内部可变状态的事务管理对象，其中包含当前事务、数据库连接、对象映射和待提交的修改。

多个线程或协程同时使用同一个 Session，可能导致事务状态和对象状态发生冲突。

通常同步应用为每个并发工作线程建立独立 Session，异步应用为每个并发任务建立独立 AsyncSession。

#### Q8. 异步数据库访问有什么优势？

异步数据库访问允许协程在等待数据库 I/O 时将执行权交还给事件循环，使应用能够继续处理其他任务。

相比阻塞式访问，它可以提高 I/O 密集型应用的并发处理能力，减少等待期间的线程占用。

在 FastAPI 项目中，可以通过 AsyncEngine、AsyncSession 和异步 PostgreSQL 驱动实现异步数据库访问。

数据库自身的查询性能仍然主要由索引、执行计划、资源和并发控制决定。

#### Q9. FastAPI 如何管理数据库 Session？

通常在应用进程中创建统一的 Engine 和 Session 工厂，再通过 FastAPI 的 Depends 和 yield 依赖函数为每个请求提供独立 Session。

请求处理过程中使用 Session 完成数据访问，在业务层明确管理事务的提交与回滚。

请求结束后，通过上下文管理器关闭 Session，并释放相关数据库连接资源。

这种方式可以实现连接复用、请求级会话隔离和统一资源管理。

#### Q10. 什么是数据库连接池？为什么需要连接池？

数据库连接池是一种复用数据库连接的资源管理机制。

通过维护可重复使用的连接，避免每次请求都重新建立 TCP 连接、完成数据库认证和初始化相关资源。

SQLAlchemy 可以通过 pool_size、max_overflow、pool_timeout 等参数控制连接池容量和等待行为。

连接池的核心价值是减少连接建立开销，同时限制应用使用数据库资源的并发规模。

#### Q11. 数据库连接池耗尽了怎么办？

首先需要检查是否存在 Session 未关闭、长事务、慢 SQL 或严重锁等待等问题。

其次，可以通过缩短事务、优化查询、合理控制并发以及修复连接泄漏降低连接占用时间。

如果数据库仍有足够的资源余量，再根据实际请求负载调整连接池容量。

对于大量应用实例，可以进一步考虑 PgBouncer 等独立连接池代理，提高数据库连接的复用效率。

#### Q12. 什么是 Alembic？为什么需要数据库迁移？

Alembic 是 SQLAlchemy 生态中的数据库迁移工具，用于管理数据库结构的版本演进。

项目迭代过程中，ORM 模型可能增加字段、修改约束或调整索引，需要通过迁移脚本将已有数据库更新到新结构。

Alembic 通过 revision、upgrade 和 downgrade 等机制维护迁移版本，使数据库结构能够与应用代码进行协同部署。

对于大型生产表，还需要考虑数据回填、锁影响和新旧代码兼容性。

#### Q13. 什么是 N+1 查询问题？如何解决？

N+1 查询指先执行一次查询获取 N 条主体记录，随后访问每条记录的关联对象时，又分别执行 N 次额外查询。

该问题通常由 ORM 的懒加载机制引起，会增加数据库访问次数和网络通信开销。

可以通过 selectinload 批量加载关联对象，或者通过 joinedload 使用 JOIN 一次性加载相关数据。

实际选型需要根据关联数据规模和关系类型决定。

#### Q14. 什么是 SQL 注入？如何防止？

SQL 注入是指外部输入被错误地作为 SQL 结构执行，从而改变原有查询逻辑。

主要防御方式是参数化查询，将 SQL 语句结构与用户输入值分离，由数据库驱动进行参数绑定。

对于动态表名、列名和排序方向等结构性参数，应通过白名单进行控制。

同时应结合数据库最小权限原则、业务权限校验和查询资源限制降低风险。

#### Q15. Repository 和 Service 有什么区别？

Repository 是数据访问层，负责数据库查询、插入、更新等持久化操作。

Service 是业务逻辑层，负责业务规则校验、流程编排以及事务边界管理。

在复杂业务中，Service 可以通过同一个 Session 调用多个 Repository，并统一提交或回滚事务，从而保证多个数据库操作具有一致的业务语义。

这种分层能够提高代码的可维护性、可测试性和业务逻辑复用能力。

#### Q16. 为什么不应该在 Repository 中随意 commit？

因为一个完整业务操作可能涉及多个 Repository 和多张数据库表。

如果每个 Repository 都独立提交，就会将同一个业务操作拆成多个独立事务。一旦后续操作失败，已经提交的数据无法通过当前事务统一回滚。

因此通常由 Service 或 Unit of Work 统一管理事务边界，Repository 负责具体数据操作。

#### Q17. 如何设计 Agent 系统中的数据库事务边界？

我会按照任务生命周期将数据库操作划分为多个短事务。

首先在任务创建阶段保存请求参数、幂等键和任务记录。

其次在任务领取阶段通过原子更新或行锁获取执行资格，并提交事务释放连接和锁。

模型调用、工具执行等耗时操作在数据库事务之外完成。

最后通过独立事务校验执行资格，保存执行证据和最终结果，并更新业务状态。

这种方式可以减少长事务和锁竞争，同时结合执行租约、幂等机制和结果核验提高系统可靠性。

### 第四部分：本阶段重点总结

#### 一、知识掌握优先级

| 知识点 | 重要程度 | 掌握要求 |
|--------|--------|--------|
| ORM 的基本原理 | ★★★★★ | 熟练解释 |
| Engine、Session、Connection | ★★★★★ | 掌握生命周期 |
| SQLAlchemy CRUD | ★★★★★ | 熟练编写 |
| flush、commit、rollback | ★★★★★ | 理解事务语义 |
| AsyncSession | ★★★★★ | 熟练使用 |
| FastAPI 数据库依赖注入 | ★★★★★ | 熟练开发 |
| 数据库连接池 | ★★★★★ | 理解配置和排查 |
| Alembic | ★★★★★ | 掌握迁移流程 |
| N+1 查询 | ★★★★★ | 能够识别和优化 |
| SQL 注入 | ★★★★★ | 掌握安全写法 |
| Repository、Service | ★★★★★ | 理解项目分层 |
| JSONB、UPSERT | ★★★★★ | PostgreSQL 项目重点 |
| Identity Map、Unit of Work | ★★★★☆ | 理解内部机制 |
| PgBouncer | ★★★☆☆ | 了解用途 |
| SQLAlchemy 源码 | ★☆☆☆☆ | 暂不深入 |

#### 二、最容易混淆的概念

| 概念 A | 概念 B | 核心区别 |
|--------|--------|--------|
| psycopg | SQLAlchemy | 数据库驱动与数据库访问工具 |
| Core | ORM | SQL 表达式与对象映射 |
| Engine | Session | 应用级入口与工作单元 |
| Connection | Session | 连接使用与事务对象管理 |
| add | flush | 对象登记与发送 SQL |
| flush | commit | 事务内同步与正式提交 |
| refresh | expire | 立即重新加载与标记过期 |
| ForeignKey | relationship | 数据库约束与 ORM 关联 |
| Pydantic | ORM Model | 接口数据校验与持久化映射 |
| default | server_default | 应用侧默认值与数据库默认值 |
| create_all | Alembic | 表初始化与结构版本演进 |
| Repository | Service | 数据访问与业务逻辑 |
| selectinload | joinedload | 批量关联查询与 JOIN 加载 |

#### 三、本阶段知识体系

```mermaid
flowchart TD
    n1["Python数据库工程开发"]
    n2["数据库访问"]
    n1 --> n2
    n3["psycopg / asyncpg"]
    n2 --> n3
    n4["SQLAlchemy Core"]
    n2 --> n4
    n5["SQLAlchemy ORM"]
    n2 --> n5
    n6["核心对象"]
    n1 --> n6
    n7["Engine"]
    n6 --> n7
    n8["Connection"]
    n6 --> n8
    n9["Session"]
    n6 --> n9
    n10["Identity Map"]
    n6 --> n10
    n11["Unit of Work"]
    n6 --> n11
    n12["数据操作"]
    n1 --> n12
    n13["Model定义"]
    n12 --> n13
    n14["CRUD"]
    n12 --> n14
    n15["relationship"]
    n12 --> n15
    n16["flush / commit"]
    n12 --> n16
    n17["rollback / refresh"]
    n12 --> n17
    n18["后端集成"]
    n1 --> n18
    n19["AsyncSession"]
    n18 --> n19
    n20["FastAPI Depends"]
    n18 --> n20
    n21["Pydantic Schema"]
    n18 --> n21
    n22["连接池"]
    n18 --> n22
    n23["PgBouncer"]
    n18 --> n23
    n24["工程维护"]
    n1 --> n24
    n25["Alembic"]
    n24 --> n25
    n26["数据库迁移"]
    n24 --> n26
    n27["N+1查询"]
    n24 --> n27
    n28["预加载"]
    n24 --> n28
    n29["SQL注入防护"]
    n24 --> n29
    n30["项目架构"]
    n1 --> n30
    n31["Router"]
    n30 --> n31
    n32["Repository"]
    n30 --> n32
    n33["Service"]
    n30 --> n33
    n34["事务边界"]
    n30 --> n34
    n35["异步Worker"]
    n30 --> n35
    n36["幂等与故障恢复"]
    n30 --> n36
```

至此，第六阶段完成。

**第七阶段：AI Agent 项目实战与数据库综合系统设计。**

最后一个阶段重点学习以下内容：

- PostgreSQL 与 pgvector，HNSW、IVFFlat。
- pgvector 与 Qdrant、Milvus 的选型。
- RAG 文档管理、索引版本与数据一致性。
- Agent 分层记忆的数据库设计。
- 评测结果、执行证据和审计记录。
- Outbox、CDC 与可靠任务调度。
- PostgreSQL RLS 与多租户权限隔离。
- PostgreSQL、Redis、FastAPI 的整体协同架构。

这一阶段将把前面所有数据库知识与 AI Agent 工程串联起来。结束后，再统一进行 PostgreSQL 与 MySQL 的查漏补缺、高频面试题去重和系统化整理。

2026/12/13 20:25:42 · gpt-6-2-thinking

最后一阶段会以 AgentHub 的数据架构为主线，重点补充 pgvector、RAG 数据一致性、Outbox 和 RLS，已经讲过的索引、事务和 ORM 不再重复展开。

> **已搜索 13 个网站**
>
>
>
> 思考了 2m 28s

## 7. AI Agent 项目实战与综合面试

### 本章结构图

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

这是 PostgreSQL 学习的最后一个阶段。

前六个阶段已经掌握了关系型数据库的核心知识，包括 SQL、数据建模、索引、事务、MVCC、持久化和 SQLAlchemy 工程开发。

这一阶段主要将这些知识与 AI Agent、RAG、Redis、FastAPI 和消息队列串联起来，同时补充几个尚未深入学习的重要技术。

本阶段分为以下模块：

- pgvector 向量检索与数据库选型。
- RAG 文档管理与数据一致性。
- Agent 分层记忆与上下文存储。
- Agent 评测、执行证据与审计。
- Outbox 与可靠任务调度。
- RLS 与多租户权限隔离。
- 数据库性能监控与综合系统设计。

### 第一部分：核心知识学习

#### 一、AI Agent 系统中的数据库整体架构

首先从整体上理解不同存储组件的职责。

|  |  |
|---|---|
|  |  |
|  |  |
|  |  |
|  |  |


| 存储组件 | 核心定位 | 主要特点 |
|--------|--------|--------|
| PostgreSQL | 权威业务数据源 | 事务、约束、关联查询 |
| Redis | 高速运行时数据层 | 低延迟、原子操作、TTL |
| Qdrant / Milvus | 向量检索层 | 相似度搜索、向量索引 |
| 对象存储 | 大型文件存储层 | 大容量、文件生命周期管理 |
| Python 内存 | 进程内部临时数据 | 访问速度快、使用简单 |

对于 Agent 系统，最重要的是明确每类数据的权威来源。

例如任务最终是否成功，以 PostgreSQL 中经过核验的业务记录为准；Redis 可以缓存任务进度；向量数据库负责检索相关文档，而 PostgreSQL 负责维护文档所属知识库、访问权限和版本信息。

#### 二、pgvector：PostgreSQL 向量检索

##### 1. 什么是 pgvector？

pgvector 是 PostgreSQL 的开源扩展，为 PostgreSQL 增加向量数据类型、相似度计算和向量索引能力。

安装对应扩展后，在数据库中启用：

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

创建向量数据表：

```sql
CREATE TABLE document_chunks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    document_id BIGINT NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(1024)
);
```

其中 `VECTOR(1024)` 表示一个具有 1024 个维度的向量。

以 AgentHub 使用过的 BGE-M3 为例，其 Dense Embedding 可以保存为这种向量类型。

##### 2. 向量相似度计算

之前学习 RAG 时已经接触过三种常见的向量距离或相似度计算方式。

| 计算方式 | pgvector 运算符 | 用途 |
|--------|--------|--------|
| 欧氏距离 L2 | `<->` | 计算向量空间距离 |
| 余弦距离 | `<=>` | 衡量向量方向差异 |
| 负内积 | `<#>` | 内积相似度检索 |

余弦相似度：

$$
\cos(A,B)=\frac{A\cdot B}{\|A\|\|B\|}
$$

余弦距离：

$$
d(A,B)=1-\cos(A,B)
$$

距离越小，代表两个向量越相似。

使用 SQL 查询最相似的 10 个文档切片：

```sql
SELECT
    id,
    content,
    embedding <=> :query_vector AS distance
FROM document_chunks
ORDER BY embedding <=> :query_vector
LIMIT 10;
```

其中 `:query_vector` 是应用程序传入的查询向量。

如果希望返回余弦相似度：

```sql
SELECT
    content,
    1 - (embedding <=> :query_vector) AS similarity
FROM document_chunks
ORDER BY embedding <=> :query_vector
LIMIT 10;
```

##### 3. 精确检索与近似检索

向量检索主要分为两种方式。



```mermaid
flowchart TD
    n1["精确检索（Exact Search）"]
    n2["Query Vector"]
    n3["计算与所有候选向量的距离"]
    n4["排序并返回TopK"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```





```mermaid
flowchart TD
    n1["近似最近邻检索（ANN）"]
    n2["Query Vector"]
    n3["通过向量索引定位候选区域"]
    n4["计算部分候选向量的距离"]
    n5["返回近似TopK"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



| 对比维度 | 精确检索 | ANN 检索 |
|--------|--------|--------|
| 搜索范围 | 全部候选向量 | 部分候选向量 |
| 最近邻召回 | 精确 | 可能遗漏部分最近邻 |
| 查询开销 | 数据量增长时较高 | 通常更低 |
| 索引成本 | 无需 ANN 索引 | 需要构建和维护索引 |
| 典型用途 | 小型知识库、评测基线 | 大规模向量检索 |

pgvector 支持精确搜索，也支持 HNSW 和 IVFFlat 两种主要近似向量索引。

#### 三、HNSW 与 IVFFlat 向量索引

这是向量数据库面试中的高频知识，也与你之前学习的 RAG 检索直接相关。

##### 1. HNSW：分层可导航小世界图

HNSW（Hierarchical Navigable Small World）通过多层图结构实现快速近邻搜索。



```mermaid
flowchart TD
    n1["高层：少量节点，快速定位大致区域"]
    n2["A D"]
    n3["中层：更多节点，缩小搜索范围"]
    n4["A B D F"]
    n5["底层：包含所有节点，精细搜索"]
    n6["A ─ B ─ C ─ D ─ E ─ F ─ G"]
    n7["└ ┘ └ ┘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



它的分层导航思想与之前学习的跳表具有相似之处，但 HNSW 本质上是多层近邻图，而不是有序链表。

查询过程：



```mermaid
flowchart TD
    n1["从高层入口节点开始"]
    n2["沿邻居节点寻找更近的向量"]
    n3["逐层向下缩小搜索范围"]
    n4["在底层搜索候选近邻"]
    n5["返回TopK"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



创建索引：

```sql
CREATE INDEX idx_chunks_hnsw
ON document_chunks
USING hnsw (embedding vector_cosine_ops);
```

三个重要参数：

| 参数 | 核心作用 |
|--------|--------|
| m | 控制图中节点的连接数量 |
| ef_construction | 控制索引构建时的搜索范围 |
| ef_search | 控制查询时的搜索范围 |

例如：

```sql
SET hnsw.ef_search = 100;
```

增大 `ef_search` 通常可以提高近邻召回率，同时增加查询开销。

##### 2. IVFFlat：倒排文件向量索引

IVFFlat 的核心思想是先对向量进行聚类，再搜索与查询向量最接近的部分聚类。



```mermaid
flowchart TD
    n1["所有向量"]
    n2["聚类划分"]
    n3["├ Cluster A：向量1、2、3"]
    n4["├ Cluster B：向量4、5、6"]
    n5["├ Cluster C：向量7、8、9"]
    n6["└ Cluster D：向量10、11、12"]
    n7["查询向量"]
    n8["寻找最接近的聚类中心"]
    n9["搜索对应聚类中的向量"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



创建索引：

```sql
CREATE INDEX idx_chunks_ivf
ON document_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

其中：



```mermaid
flowchart TD
    n1["lists 聚类数量"]
    n2["probes 每次查询搜索的聚类数量"]
    n1 --> n2
```



设置搜索范围：

```sql
SET ivfflat.probes = 10;
```

搜索的聚类越多，通常召回率越高，但查询成本也越大。

IVFFlat 通常需要先拥有一定数量的代表性向量，再进行聚类和索引构建。

##### 3. HNSW 与 IVFFlat 对比

| 对比维度 | HNSW | IVFFlat |
|--------|--------|--------|
| 核心结构 | 多层近邻图 | 向量聚类 |
| 是否需要预先聚类训练 | 否 | 是 |
| 查询性能与召回率权衡 | 通常较好 | 取决于聚类效果 |
| 索引构建速度 | 通常较慢 | 通常较快 |
| 内存开销 | 较高 | 相对较低 |
| 主要调优参数 | ef_search、m | lists、probes |

对于常见 RAG 应用，可以优先将 HNSW 作为 ANN 检索方案，并通过精确检索建立对照基线，实际选择取决于数据规模、更新频率、内存预算和召回率要求。[[GitHub - pgvector/pgvector: Open-source vector similarity search for Postgres](https://github.com/pgvector/pgvector?utm_source=chatgpt.com); [pgvector/README.md at master · pgvector/pgvector](https://github.com/pgvector/pgvector/blob/master/README.md?utm_source=chatgpt.com)]

##### 4. ANN 召回率与 RAG 召回率的区别

这两个指标非常容易混淆。

假设精确向量检索返回的 Top10 中，有 9 条也被 ANN 检索找到了。

$$
Recall_{ANN}@10=\frac{9}{10}=90\%
$$

它衡量的是近似索引对精确最近邻结果的还原能力。

而 RAG 的 Recall\@K 衡量的是检索结果对真实相关文档或标准证据的覆盖能力。

```mermaid
flowchart TD
    n1["ANN Recall"]
    n2["与精确向量检索结果比较"]
    n1 --> n2
    n3["RAG Recall"]
    n4["与标准相关文档、证据比较"]
    n3 --> n4
```

即使 ANN Recall 达到 100%，如果 Embedding 模型本身效果不好，RAG 检索质量仍然可能很差。

因此向量数据库性能评测和 Embedding 模型质量评测属于不同层次。

#### 四、pgvector、Qdrant 与 Milvus 如何选择？

##### 1. pgvector 的核心优势

pgvector 最大的优势是将关系型数据与向量数据放在同一个数据库中。

例如同时进行业务条件过滤和语义检索：

```sql
SELECT
    c.content,
    c.embedding <=> :query_vector AS distance
FROM document_chunks AS c
JOIN documents AS d
    ON c.document_id = d.id
WHERE d.tenant_id = :tenant_id
  AND d.knowledge_base_id = :kb_id
  AND d.status = 'ready'
  AND d.deleted_at IS NULL
ORDER BY c.embedding <=> :query_vector
LIMIT 10;
```

在同一条 SQL 中可以完成：



租户过滤 + 知识库过滤 + 文档状态检查 + 向量相似度计算 + TopK检索



而且业务记录与向量数据可以共同参与 PostgreSQL 事务。

对于近似向量索引，还需要关注过滤条件对召回率的影响。ANN 搜索后进行条件过滤时，候选结果可能不足。可以通过扩大搜索范围、迭代扫描、分区或者针对小范围数据进行精确检索解决。[[pgvector/README.md at master · pgvector/pgvector](https://github.com/pgvector/pgvector/blob/master/README.md?plain=1&utm_source=chatgpt.com)]

##### 2. 三种方案对比

| 对比维度 | pgvector | Qdrant | Milvus |
|--------|--------|--------|--------|
| 技术定位 | PostgreSQL 扩展 | 专用向量数据库 | 专用向量数据库 |
| SQL 关联查询 | 原生支持 | 主要使用检索 API | 主要使用检索 API |
| 关系型事务 | 原生支持 | 不以通用关系事务为核心 | 不以通用关系事务为核心 |
| 元数据过滤 | SQL、关系型索引 | Payload Index | Scalar Filter |
| 混合检索 | 结合全文检索实现 | 原生支持 | 原生支持 |
| 部署复杂度 | 较低 | 相对较低 | 分布式部署较复杂 |
| 核心优势 | 业务数据与向量统一管理 | 向量检索与过滤 | 大规模分布式检索 |

Qdrant 提供向量检索、Payload 索引与混合检索能力，Milvus 则提供专门的向量存储和可扩展的分布式检索架构。[[Indexing](https://qdrant.tech/documentation/indexing/?utm_source=chatgpt.com); [Hybrid Queries](https://qdrant.tech/documentation/hybrid-queries/?utm_source=chatgpt.com); [Milvus Architecture Overview](https://milvus.io/docs/architecture_overview.md?utm_source=chatgpt.com)]

##### 3. 实际项目如何选型？

```text
已有PostgreSQL
向量规模适中
需要大量关系查询和事务
        │
        └── pgvector

独立RAG检索服务
需要Dense + Sparse + Hybrid
复杂元数据过滤
        │
        └── Qdrant

向量规模较大
需要独立扩展检索和存储资源
        │
        └── Milvus等分布式方案
```

对于 AgentHub，已经建立的独立向量检索与评测体系具有复用价值，没有必要仅仅因为 PostgreSQL 支持 pgvector 就迁移现有检索后端。

pgvector 更适合作为新的检索后端选项，通过真实实验比较：

- Recall\@K、nDCG\@K、MRR。
- 查询 P95、P99 延迟。
- 索引构建时间。
- 内存和磁盘占用。
- 并发检索吞吐量。
- 元数据过滤后的召回能力。

技术选型应该根据实际负载和实验结果决定，而不是仅根据向量数量划定固定的适用范围。

#### 五、RAG 文档管理与数据一致性

这一部分是 PostgreSQL 在 RAG 项目中最重要的工程应用。

##### 1. RAG 数据入库的完整流程

```text
用户上传文档
      │
      ▼
保存原始文件
      │
      ▼
PostgreSQL创建文档记录
status = pending
      │
      ▼
异步Worker
      ├── 文档解析
      ├── 文本清洗
      ├── Chunk切分
      ├── Embedding计算
      └── 向量写入
      │
      ▼
核验索引构建结果
      │
      ▼
PostgreSQL更新状态
status = ready
      │
      ▼
文档正式参与检索
```

PostgreSQL 负责管理整个文档生命周期。

##### 2. 文档相关的数据模型

| 数据表 | 核心字段 | 作用 |
|--------|--------|--------|
| knowledge_bases | id、tenant_id、active_version | 知识库管理 |
| documents | id、kb_id、file_uri、status | 原始文档管理 |
| document_versions | document_id、content_hash、version | 文档版本管理 |
| document_chunks | id、version_id、chunk_index | 切片管理 |
| index_versions | model_version、chunk_config、status | 索引构建版本 |
| ingestion_jobs | status、attempt_count、lease_fence | 入库任务管理 |

其中 `content_hash` 可以用于判断文件内容是否发生变化。

索引版本则需要绑定影响向量检索结果的配置：

```mermaid
flowchart TD
    n1["index_version"]
    n2["Embedding模型及版本"]
    n1 --> n2
    n3["向量维度"]
    n1 --> n3
    n4["距离度量方式"]
    n1 --> n4
    n5["Chunk切分策略"]
    n1 --> n5
    n6["Chunk Size"]
    n1 --> n6
    n7["Chunk Overlap"]
    n1 --> n7
    n8["文档版本集合"]
    n1 --> n8
```

##### 3. 为什么需要索引版本管理？

假设知识库原来使用 Embedding 模型 A，现在准备切换到模型 B。

如果直接覆盖原有向量：



```mermaid
flowchart TD
    n1["文档1 模型B向量"]
    n2["文档2 模型B向量"]
    n3["文档3 模型A向量"]
    n4["文档4 模型A向量"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



不同模型生成的向量可能属于不同的语义空间，混合使用会破坏检索质量。

更好的方式是采用版本化索引。

```text
当前线上版本 V1
Embedding Model A
       │
       └── 继续提供服务

后台构建版本 V2
Embedding Model B
       │
       ├── 重新生成Embedding
       ├── 构建向量索引
       ├── 完整性检查
       └── 检索效果评测
               │
               ▼
      PostgreSQL切换active_version
               │
               ▼
         V2正式提供服务
```

切换版本：

```sql
UPDATE knowledge_bases
SET active_version = :new_version
WHERE id = :kb_id
  AND active_version = :old_version
RETURNING active_version;
```

通过原子条件更新，可以防止多个并发索引构建任务错误覆盖当前版本。

每次 RAG 请求应当绑定查询时获得的索引版本，检索、缓存和引用证据都使用该版本。旧索引保留至相关请求完成，再按照策略清理。

##### 4. PostgreSQL 与向量数据库如何保证一致性？

这是典型的跨存储系统一致性问题。



```mermaid
flowchart TD
    n1["PostgreSQL 写入成功"]
    n2["Qdrant 写入失败"]
    n1 --> n2
```



或者：



```mermaid
flowchart TD
    n1["Qdrant 写入成功"]
    n2["PostgreSQL 更新状态失败"]
    n1 --> n2
```



由于 PostgreSQL 和 Qdrant 属于不同的存储系统，普通数据库事务不能同时回滚两者。

常用设计是：

| 机制 | 解决的问题 |
|--------|--------|
| 状态机 | 区分未完成与可用数据 |
| Outbox | 保证索引更新任务能够被可靠发布 |
| 确定性 Chunk ID | 重试时避免重复向量 |
| 幂等 Upsert | 支持失败后的重新执行 |
| 索引版本 | 隔离不同构建批次 |
| 对账与补偿 | 发现并修复两侧不一致 |

例如每个 Chunk 使用稳定的标识：

```python
import hashlib

def make_chunk_id(version_id, chunk_index):
    raw = f"{version_id}:{chunk_index}"
    return hashlib.sha256(raw.encode()).hexdigest()
```

如果目标向量数据库要求 UUID，可以进一步使用 UUIDv5 等确定性标识。

Worker 因网络异常重试写入时，使用相同 ID 执行 Upsert，就可以避免重复创建相同的切片向量。

##### 5. 对账（Reconciliation）

对账是指比较多个系统中的实际数据状态与预期状态，发现缺失、重复或错误的数据。



PostgreSQL预期存在：

Chunk A、B、C、D

向量数据库实际存在：

Chunk A、B、C、E



对账结果：



缺失：D

多余：E

修复：重新写入D，核实并清理E



除了 ID，还可以检查文档版本、模型版本、内容哈希和向量维度。

对于文档删除或权限撤销，应及时在权威数据库中阻止对应内容被检索使用，并在向量数据库完成物理清理之前，对候选结果重新校验权限。

**RAG 数据一致性的核心是：版本化构建、原子发布、幂等写入、权限过滤与后台对账。**

#### 六、Agent 分层记忆的数据库设计

之前 Redis 课程学习过短期记忆，这里从整个持久化体系出发进行设计。

##### 1. 记忆的存储层次

```text
Agent Memory
│
├── 工作记忆
│   └── 当前推理状态、工具执行上下文
│       Python内存 / Redis
│
├── 短期记忆
│   └── 最近对话窗口
│       Redis + PostgreSQL
│
├── 情景记忆
│   └── 历史任务、事件、交互经历
│       PostgreSQL
│
├── 语义记忆
│   └── 可复用知识、用户偏好
│       PostgreSQL + 向量数据库
│
└── 持久化执行状态
    └── Agent运行检查点
        PostgreSQL
```

##### 2. 对话历史的数据模型

```sql
CREATE TABLE messages (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    session_id UUID NOT NULL,
    sequence_no BIGINT NOT NULL,

    role TEXT NOT NULL,
    content TEXT,
    metadata JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (session_id, sequence_no)
);
```

其中：

| 字段 | 用途 |
|--------|--------|
| session_id | 所属会话 |
| sequence_no | 会话内消息顺序 |
| role | system、user、assistant、tool |
| content | 文本内容 |
| metadata | 工具调用、多模态信息等 |

联合唯一约束既可以避免消息顺序编号重复，也能够服务按照会话和消息顺序进行查询。

并发生成 `sequence_no` 时，可以使用会话级原子计数器分配。

##### 3. Checkpoint：Agent 执行检查点

除了对话历史，还需要保存 Agent 的执行状态。

假设 Agent 执行流程为：



```mermaid
flowchart TD
    n1["分析任务"]
    n2["检索知识"]
    n3["调用工具A"]
    n4["等待审批"]
    n5["调用工具B"]
    n6["生成结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



执行到等待审批阶段时，可以持久化当前检查点：

```json
{
    "run_id": "run_001",
    "step": 4,
    "next_node": "execute_tool_b",
    "status": "waiting_approval",
    "state_version": 12,
    "approval_id": "approval_001"
}
```

审批完成后，Agent 可以从已保存的状态继续执行，而不需要从第一步重新开始。

检查点通常保存：

| 字段 | 作用 |
|--------|--------|
| run_id | 所属运行任务 |
| checkpoint_version | 检查点版本 |
| current_node | 当前执行节点 |
| state | 运行状态 JSONB |
| parent_checkpoint_id | 上一个检查点 |
| created_at | 保存时间 |

对于存在外部副作用的工具调用，恢复时还需要查询实际执行记录与幂等状态，确保已完成的操作不会被错误重放。

##### 4. 记忆、检查点和执行轨迹的区别

| 概念 | 核心用途 |
|--------|--------|
| Memory | 为后续模型推理提供相关信息 |
| Checkpoint | 恢复程序执行状态 |
| Trace | 记录实际发生的执行过程 |
| Audit Log | 记录需要审计的业务行为 |

这四类数据可能包含重叠内容，但设计目标不同。

对话记忆主要服务于模型，检查点主要服务于 Agent Runtime，执行轨迹主要服务于调试和评测，审计记录主要服务于业务核验与权限追踪。

#### 七、Agent 评测系统与执行证据的数据建模

这部分与你的 AgentHub 项目最紧密相关。

##### 1. Agent 评测的核心数据模型

```mermaid
flowchart TD
    n1["Dataset 测试数据集"]
    n2["TestCase 测试用例"]
    n1 --> n2
    n3["EvaluationRun 评测任务"]
    n4["ConfigSnapshot 配置快照"]
    n3 --> n4
    n5["EvaluationResult 用例结果"]
    n3 --> n5
    n6["MetricScore 指标得分"]
    n5 --> n6
    n7["ToolCall 工具调用"]
    n5 --> n7
    n8["ExecutionEvidence 执行证据"]
    n5 --> n8
    n9["VerificationResult 核验结果"]
    n5 --> n9
```

其中需要重点区分：



测试用例：系统应该完成什么？

执行轨迹：Agent实际做了什么？

执行证据：如何证明操作真实发生？

核验结果：实际业务结果是否满足要求？

评分结果：根据核验结果如何计算分数？



##### 2. 执行证据与评分结果应该分离

如果直接在工具调用记录中保存：

```json
{
    "tool": "create_ticket",
    "success": true,
    "score": 1.0
}
```

系统将很难区分这个成功状态来自模型自述、工具返回值还是经过真实业务核验的结果。

更合理的数据设计是：

| 数据表 | 存储内容 |
|--------|--------|
| tool_calls | 工具名称、参数、调用身份 |
| execution_events | 实际派发与执行过程 |
| evidence | 外部返回记录、数据来源、执行产物 |
| verification_results | 证据核验结果与核验依据 |
| metric_scores | 评分器计算出的指标得分 |
| evaluation_results | 最终用例级评测结果 |

数据处理链路：

```mermaid
flowchart TD
    n1["真实工具执行"]
    n2["采集执行证据"]
    n3["Verifier核验"]
    n4["确定证据可信等级"]
    n5["Scorer计算指标"]
    n6["聚合最终评测结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```

这与你之前 AgentHub 评测体系中建立的证据核验、评分器 Registry 和多场景评分机制相对应。

##### 3. 如何支持历史结果重新评分？

假设某次 Agent 执行已经完成，后来评分算法从 V1 升级至 V2。

如果执行证据和评分结果相互独立，就可以在满足证据完整性的条件下，使用历史证据重新评分，而不需要再次调用模型和外部工具。



```mermaid
flowchart TD
    n1["原始执行轨迹"]
    n2["已保存执行证据"]
    n3["├ Scorer V1 0.82"]
    n4["└ Scorer V2 0.87"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



评分表可以包含：

```sql
CREATE TABLE metric_scores (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,

    result_id UUID NOT NULL,
    metric_name TEXT NOT NULL,
    scorer_version TEXT NOT NULL,
    input_revision TEXT NOT NULL,

    score DOUBLE PRECISION,
    details JSONB,

    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (
        result_id,
        metric_name,
        scorer_version,
        input_revision
    )
);
```

这里 `input_revision` 用于标识本次评分所使用的证据版本、评测配置等输入条件。

这种设计具有三个工程价值：

- 减少重复执行模型和工具产生的成本。
- 支持评分算法的版本回归测试。
- 保留历史评分结果及其计算依据。

#### 八、审计日志与事件记录

Agent 系统可以执行真实业务操作，因此需要能够追踪操作过程。

##### 1. 什么是审计日志？

审计日志（Audit Log）主要记录：



谁 在什么时间 基于什么权限 对什么资源 执行了什么操作 产生了什么结果



示例：

```sql
CREATE TABLE audit_logs (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,

    tenant_id BIGINT NOT NULL,
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,

    request_id TEXT,
    run_id UUID,

    details JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

典型审计事件：

```text
agent.created
agent.config.updated
tool.dispatch.allowed
tool.dispatch.denied
approval.granted
approval.rejected
evidence.verified
evaluation.completed
```

##### 2. 普通日志与审计日志的区别

| 对比维度 | 普通日志 | 审计日志 |
|--------|--------|--------|
| 主要用途 | 调试、排查故障 | 追踪业务操作 |
| 记录内容 | 异常、堆栈、运行信息 | 操作人、资源、行为、结果 |
| 数据格式 | 文本或结构化日志 | 通常为结构化数据 |
| 保存周期 | 按运维需求 | 按业务和合规需求 |
| 修改权限 | 根据日志系统配置 | 通常严格限制修改和删除 |

审计表可以采用 Append-only（仅追加）设计，让普通应用角色只有查询和新增权限。

对于更高等级的审计要求，可以结合独立存储、不可变备份、哈希校验和外部可信记录。

同时需要避免将 API Key、密码等敏感信息直接写入日志。

##### 3. Event Sourcing：事件溯源

事件溯源是通过保存业务状态变化事件，并由历史事件推导当前状态的一种架构设计。



```mermaid
flowchart TD
    n1["AgentCreated"]
    n2["AgentConfigured"]
    n3["RunStarted"]
    n4["ToolExecuted"]
    n5["RunCompleted"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



完整的 Event Sourcing 会将事件作为权威状态来源，可以通过事件重放构建当前状态。

但对于一般 Agent 项目，更容易落地的方式是：



业务状态表 + 追加式执行事件 + 审计日志



能够保留运行历史，同时保持普通 SQL 查询与事务管理的简单性。现阶段了解事件溯源的设计思想即可。

#### 九、Outbox：数据库与消息队列的一致性

这是整个 PostgreSQL 与 Redis 课程结合最重要的一个知识点。

##### 1. 什么是双写问题？

假设用户创建一次 Agent 评测任务，需要执行：

```python
db.create_evaluation_task()

redis.publish_task()
```

这是两个独立系统的写入操作。

可能出现以下情况：

| 数据库 | 消息队列 | 结果 |
|--------|--------|--------|
| 成功 | 成功 | 正常执行 |
| 成功 | 失败 | 任务已创建，但 Worker 收不到消息 |
| 失败 | 成功 | Worker 收到不存在的任务 |

简单调整两个操作的执行顺序无法彻底解决问题。

这就是双写问题（Dual Write Problem）。

##### 2. Transactional Outbox

Outbox 的核心思想是：**将业务数据和待发送的事件放入同一个数据库事务中保存。**



```mermaid
flowchart TD
    n1["FastAPI"]
    n2["PostgreSQL事务"]
    n3["├ INSERT evaluation_runs"]
    n4["└ INSERT outbox_events"]
    n5["COMMIT"]
    n6["后台Publisher"]
    n7["Redis Stream / Kafka / RabbitMQ"]
    n8["Worker消费"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



数据库只需要保证两个 INSERT 共同成功或共同失败。

##### 3. Outbox 表设计

```sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    event_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    payload JSONB NOT NULL,

    status TEXT NOT NULL DEFAULT 'pending',
    attempt_count INTEGER DEFAULT 0,

    created_at TIMESTAMPTZ DEFAULT NOW(),
    published_at TIMESTAMPTZ
);
```

创建评测任务：

```sql
BEGIN;

INSERT INTO evaluation_runs (id, status)
VALUES (:run_id, 'pending');

INSERT INTO outbox_events (
    event_type,
    aggregate_id,
    payload
)
VALUES (
    'evaluation.created',
    :run_id,
    :payload
);

COMMIT;
```

##### 4. 如何发布 Outbox 消息？

常见方式有两种。

| 方式 | 原理 |
|--------|--------|
| Polling Publisher | 后台进程定期查询待发布事件 |
| CDC Publisher | 从 WAL 中捕获 Outbox 表的新增记录 |

个人项目可以优先使用轮询方式：



```mermaid
flowchart TD
    n1["查询待发布事件"]
    n2["原子领取事件"]
    n3["提交数据库事务"]
    n4["向消息队列发布"]
    n5["收到可靠发布确认"]
    n6["标记事件已发布"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



可以使用上一阶段学过的 `FOR UPDATE SKIP LOCKED` 与租约机制支持多个 Publisher 并发工作。

##### 5. Outbox 如何处理重复消息？

假设 Publisher 已经成功发送消息，但是还没有更新 `published_at` 就宕机。

恢复后，它可能再次发布相同事件。

因此 Outbox 通常需要配合至少一次投递和消费者幂等处理。[[Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html?utm_source=chatgpt.com)]

可以增加一张消息消费登记表，即 Inbox：

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,

    processed_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (consumer_name, event_id)
);
```

消费者在一个事务中完成：



```mermaid
flowchart TD
    n1["登记event_id"]
    n2["├ 已处理过 跳过重复业务操作"]
    n3["└ 首次处理"]
    n4["执行业务数据库修改"]
    n5["统一提交事务"]
    n6["ACK消息"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



如果涉及外部模型调用或真实工具副作用，则应使用独立的任务状态、执行租约和下游幂等机制，而不是将整个长时间执行过程放在 Inbox 事务中。

另外，消息中间件仍然需要配置可靠的持久化与确认机制。如果消息在确认发布后又因中间件故障丢失，可以通过定期对账将长期未执行的数据库任务重新入队。

##### 6. Outbox、Inbox 与幂等的关系

```mermaid
flowchart TD
    n1["Outbox"]
    n2["解决生产者的数据库与消息双写问题"]
    n1 --> n2
    n3["Inbox"]
    n4["记录消费者已经处理的消息"]
    n3 --> n4
    n5["Idempotency"]
    n6["防止重复请求产生重复业务效果"]
    n5 --> n6
    n7["ACK"]
    n8["向消息中间件确认消费完成"]
    n7 --> n8
    n9["Lease + Fencing Token"]
    n10["管理长时间任务的执行资格"]
    n9 --> n10
```

这些机制共同构成可靠的异步任务系统。

#### 十、RLS：PostgreSQL 行级安全机制

第二阶段学习过多租户建模，这里进一步学习数据库层的数据访问控制。

##### 1. 为什么需要 RLS？

传统多租户查询：

```sql
SELECT *
FROM agents
WHERE tenant_id = :tenant_id;
```

如果业务开发中遗漏 tenant_id 条件，就可能查询到其他租户的数据。

RLS（Row-Level Security，行级安全）允许数据库根据访问策略自动限制用户能够读取和修改的数据行。

```mermaid
flowchart TD
    n1["普通GRANT权限"]
    n2["能否访问agents表？"]
    n1 --> n2
    n3["RLS策略"]
    n4["能否访问agents表中的指定记录？"]
    n3 --> n4
```

##### 2. 创建 RLS 策略

首先启用 RLS：

```sql
ALTER TABLE agents
ENABLE ROW LEVEL SECURITY;
```

为应用角色创建租户隔离策略：

```sql
CREATE POLICY tenant_isolation
ON agents
TO app_role

USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true),
        ''
    )::BIGINT
)

WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true),
        ''
    )::BIGINT
);
```

两个条件的区别：

| 条件 | 作用 |
|--------|--------|
| USING | 限制哪些现有记录可以被访问或修改 |
| WITH CHECK | 限制新增或修改后的记录是否合法 |

应用在完成身份认证和租户授权后，在事务内设置当前租户上下文：

```sql
BEGIN;

SELECT set_config(
    'app.tenant_id',
    '1001',
    true
);

SELECT * FROM agents;

COMMIT;
```

即使查询中没有显式编写 tenant_id 条件，符合策略的应用角色也只能访问对应租户的数据。

第三个参数 `true` 表示配置仅在当前事务中生效，适合连接池环境。

##### 3. RLS 的重要工程配置

```sql
ALTER TABLE agents
FORCE ROW LEVEL SECURITY;
```

PostgreSQL 中超级用户、具有 BYPASSRLS 权限的角色可以绕过 RLS，表所有者默认也可以绕过，使用 FORCE 可以让普通表所有者受到策略约束。[[PostgreSQL: Documentation: 19: 5.10. Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 19: CREATE POLICY](https://www.postgresql.org/docs/current/sql-createpolicy.html?utm_source=chatgpt.com)]

实际项目中应使用权限受限的应用数据库角色，并由可信后端代码绑定租户身份。

这类自定义事务变量本身并不是身份认证机制。如果用户能够直接执行任意 SQL 或任意修改该变量，就不能仅依靠这个策略保证租户安全。

##### 4. 完整的多租户隔离体系



```mermaid
flowchart TD
    n1["用户身份认证"]
    n2["租户成员关系与权限校验"]
    n3["可信服务端绑定tenant_id"]
    n4["├ PostgreSQL查询条件"]
    n5["├ PostgreSQL RLS策略"]
    n6["├ Redis Key租户隔离"]
    n7["├ Qdrant Payload过滤"]
    n8["└ 文件访问权限"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



| 系统 | 隔离方式 |
|--------|--------|
| PostgreSQL | tenant_id、RLS、联合外键 |
| Redis | 租户级 Key 命名空间 |
| 向量数据库 | Collection / Shard / Payload Filter |
| 对象存储 | 租户目录与访问控制 |
| FastAPI | 身份认证与权限校验 |

RLS 负责 PostgreSQL 内部的行访问控制，其他存储组件仍然需要各自实施权限隔离。

### 第二部分：综合项目设计

#### 十一、AgentHub 的完整任务执行架构

现在可以将前面学习的所有知识整合为一套完整的 Agent 执行系统。

```text
用户提交Agent任务
        │
        ▼
FastAPI
├── Pydantic参数校验
├── 身份认证
└── 业务权限校验
        │
        ▼
Service Layer
        │
        ▼
PostgreSQL事务
├── UNIQUE幂等登记
├── 创建AgentRun
├── 保存配置快照
└── 创建Outbox事件
        │
      COMMIT
        │
        ▼
Redis Stream / Celery
        │
        ▼
Worker领取任务
├── 原子条件UPDATE
├── Lease
└── Fencing Token
        │
        ▼
Agent Engine
├── PostgreSQL读取业务配置
├── Redis读取短期记忆
├── Qdrant检索相关知识
├── LLM生成执行计划
├── 工具权限与审批校验
└── 执行真实工具
        │
        ▼
Verifier
├── 核验执行结果
└── 生成可信执行证据
        │
        ▼
PostgreSQL事务
├── 校验执行资格
├── 保存执行证据
├── 保存最终结果
└── 更新任务状态
        │
      COMMIT
        │
        ├── ACK消息
        ├── Redis更新进度
        └── SSE通知前端
```

##### 各项技术分别解决什么问题？

| 技术 | 在 Agent 系统中的作用 |
|--------|--------|
| Pydantic | 参数格式校验 |
| SQLAlchemy | 数据访问与事务管理 |
| PostgreSQL UNIQUE | 业务幂等登记 |
| PostgreSQL CHECK | 数据完整性保障 |
| JSONB | 动态参数与配置快照 |
| B-tree 索引 | 任务历史与状态查询 |
| GIN 索引 | 动态参数与 JSONB 查询 |
| 部分索引 | 待执行任务快速定位 |
| MVCC | 并发读取 |
| 行锁 | 并发写入协调 |
| SKIP LOCKED | 多 Worker 并发领取 |
| Outbox | 可靠任务发布 |
| Inbox | 重复消息处理 |
| Lease | 执行资格生命周期 |
| Fencing Token | 拒绝旧执行者写入 |
| Redis | 缓存、限流、实时状态 |
| Qdrant | 知识库向量检索 |
| WAL | 数据持久化与恢复 |
| VACUUM | 历史版本清理 |
| Alembic | 数据库结构演进 |
| RLS | 租户级数据隔离 |

到这里，数据库知识不再是彼此独立的八股，而是共同解决一个完整系统的性能、正确性、可靠性和安全性问题。

#### 十二、数据库性能监控与故障排查

实际工作中，如果 Agent 平台的接口突然变慢，需要建立完整的排查思路。

##### 1. 首先确认瓶颈属于哪个组件

```mermaid
flowchart TD
    n1["Agent接口响应缓慢"]
    n2["LLM推理慢？"]
    n1 --> n2
    n3["RAG检索慢？"]
    n1 --> n3
    n4["Redis访问慢？"]
    n1 --> n4
    n5["消息队列积压？"]
    n1 --> n5
    n6["PostgreSQL访问慢？"]
    n1 --> n6
    n7["连接池耗尽"]
    n6 --> n7
    n8["SQL执行慢"]
    n6 --> n8
    n9["锁等待"]
    n6 --> n9
    n10["长事务"]
    n6 --> n10
    n11["表膨胀"]
    n6 --> n11
    n12["磁盘I/O"]
    n6 --> n12
```

可以通过 Trace ID 将 FastAPI 请求、Agent Run、数据库访问、模型调用和工具调用关联起来。

##### 2. PostgreSQL 常用监控指标

| 指标 | 排查方向 |
|--------|--------|
| Query P95 / P99 | SQL 长尾延迟 |
| Active Connections | 活跃数据库连接数量 |
| Pool Wait Time | 连接池等待时间 |
| Lock Wait Time | 锁竞争 |
| Transaction Duration | 长事务 |
| Dead Tuples | 历史元组积累 |
| Cache Hit Ratio | 缓冲区使用情况 |
| WAL Growth | 日志写入与保留压力 |
| Replication Lag | 主从同步延迟 |
| Disk Usage | 数据与索引空间 |

##### 3. 必须熟悉的运维查询

| PostgreSQL 工具 | 用途 |
|--------|--------|
| `pg_stat_activity` | 查看连接、事务及当前查询 |
| `pg_stat_statements` | SQL 性能统计 |
| `pg_locks` | 查看锁信息 |
| `pg_blocking_pids()` | 定位阻塞事务 |
| `pg_stat_user_tables` | 表访问与死元组统计 |
| `pg_stat_user_indexes` | 索引使用统计 |
| `pg_stat_replication` | 主从复制状态 |
| `pg_total_relation_size()` | 查看表及相关存储占用 |
| `EXPLAIN ANALYZE` | 分析实际执行计划 |

对于 AI 后端岗位，能够使用这些工具定位常见数据库性能问题，就已经具备了较为实用的数据库排查能力。

#### 十三、如何将数据库优化转化为项目成果？

考虑到就业目标，数据库学习最终应该能够形成真实、可验证的项目技术成果。

推荐围绕以下五个实验展开，不需要再单独开发一套大型数据库项目。

| 实验 | 对照方案 | 评估指标 |
|--------|--------|--------|
| 索引优化 | 无索引、单列索引、联合索引 | P95、扫描行数、吞吐量 |
| 并发任务领取 | 普通查询更新、条件 UPDATE、SKIP LOCKED | 重复领取数、吞吐量 |
| ORM 查询优化 | Lazy Loading、selectinload | SQL 次数、响应延迟 |
| 可靠任务恢复 | 普通双写、Outbox + 幂等 | 任务丢失率、重复执行率 |
| 向量数据库对比 | pgvector、Qdrant | Recall、nDCG、延迟、资源占用 |

其中前四个实验尤其适合 AI Agent 开发与 Python 后端岗位。

例如并发任务领取实验：

```text
测试任务：10000条

Worker数量：1 / 4 / 8 / 16

方案A：SELECT + UPDATE

方案B：原子条件UPDATE

方案C：FOR UPDATE SKIP LOCKED

故障注入：
├── Worker随机宕机
├── 重复消息
└── 执行租约过期
```

记录最终结果：



总执行时间 任务处理吞吐量 重复领取次数 重复结果提交次数 未完成任务数量 故障恢复时间



这样可以将数据库八股知识转化为可验证的工程能力和面试项目亮点。

上述架构和实验属于结合你现有项目业务提出的参考设计，本章没有实际修改或测试 AgentHub 仓库，也没有将预期优化效果当作已取得的实验成果。

### 第三部分：高频面试题与结构化回答

这一阶段主要整理综合架构和项目设计类问题，不再重复前六章的基础数据库八股。

#### Q1. PostgreSQL、Redis 和向量数据库在 Agent 系统中分别承担什么职责？

三者分别承担业务数据管理、高速运行时访问和语义检索的职责。

PostgreSQL 负责用户、权限、任务状态、执行证据和评测结果等核心业务数据，通过事务和约束保障数据完整性。

Redis 负责高频缓存、短期记忆、实时进度、接口限流和异步任务调度。

向量数据库负责文档 Embedding、语义记忆和相似度检索。

通过明确不同存储系统的职责和权威数据来源，可以兼顾访问性能、业务一致性和检索能力。

#### Q2. 什么是 pgvector？为什么有时不需要独立向量数据库？

pgvector 是 PostgreSQL 的向量检索扩展，支持向量数据类型、距离计算、精确检索以及 HNSW、IVFFlat 等近似向量索引。

其主要优势是可以在同一个数据库中完成关系型查询、元数据过滤、向量检索和事务管理，降低系统部署及跨存储数据同步的复杂度。

对于向量规模适中、业务关联查询较多的应用，pgvector 可以满足检索需求。

对于需要独立扩展检索资源或具有复杂向量检索需求的系统，则可以考虑专用向量数据库。

#### Q3. HNSW 和 IVFFlat 有什么区别？

HNSW 基于多层近邻图，通过逐层导航缩小搜索范围，再在底层图中查找近邻。

IVFFlat 基于聚类，将向量划分到不同聚类中，查询时只搜索部分相关聚类。

HNSW 通常具有较好的查询性能与召回率，但索引构建和内存成本较高。

IVFFlat 通常具有较低的索引构建及内存开销，但检索质量受到聚类效果和搜索聚类数量的影响。

实际选型需要结合召回率、查询延迟、索引成本和数据更新频率。

#### Q4. 为什么向量检索召回率很高，RAG 效果仍然可能不好？

因为向量索引召回率和 RAG 证据召回率属于不同层次的评估指标。

向量索引召回率衡量 ANN 检索结果对精确向量最近邻的覆盖程度。

RAG 证据召回率则衡量检索结果是否覆盖回答问题所需的真实相关文档和证据。

如果 Embedding 模型语义表达能力不足、文档切分不合理或者查询表达存在问题，即使 ANN 完全还原精确检索结果，也可能无法找到正确证据。

因此需要分别评估 Embedding、索引、检索融合、重排序和最终回答质量。

#### Q5. 如何保证 PostgreSQL 和向量数据库的数据一致性？

可以从状态管理、可靠发布、幂等写入和数据对账四个方面进行设计。

首先，由 PostgreSQL 管理文档版本、索引版本和入库状态，只有完成核验的数据才能正式参与检索。

其次，通过 Outbox 可靠发布文档索引构建与更新任务。

然后使用确定性的 Chunk ID 和幂等 Upsert，支持失败后的重复执行。

最后通过后台对账发现缺失、重复和版本错误的向量，并进行补偿修复。

对于 Embedding 模型升级，可以构建独立索引版本，并通过原子更新切换当前可用版本。

#### Q6. 如何设计 Agent 的分层记忆存储？

可以根据记忆的访问频率、生命周期和检索方式进行分层。

工作记忆与临时上下文使用进程内存或 Redis，短期对话通过 Redis 提供快速访问，并由 PostgreSQL 保存完整历史。

长期结构化记忆由 PostgreSQL 管理，语义记忆通过向量数据库支持相关性检索。

在存储层之上，由上下文管理模块负责记忆选择、摘要压缩和 Token 预算管理，将相关信息组织到模型输入中。

#### Q7. Agent Memory 和 Checkpoint 有什么区别？

Memory 主要用于保存能够辅助模型后续推理的信息，例如对话历史、用户偏好和长期知识。

Checkpoint 主要用于保存 Agent 程序的执行状态，包括当前节点、运行状态、任务版本和下一步执行信息。

Memory 解决模型如何利用历史信息的问题，Checkpoint 解决程序如何暂停、恢复和继续执行的问题。

对于具有审批、长时间运行和故障恢复需求的 Agent 系统，两者通常需要同时使用。

#### Q8. 为什么 Agent 评测需要将执行证据和评分结果分开存储？

执行证据描述实际发生的业务操作及其结果，而评分结果是评分器根据证据和评测规则计算出的派生数据。

将两者分开可以保留原始执行事实，支持评分结果追溯、评分算法升级和历史结果重新计算。

当评分规则发生变化时，可以在证据满足新评分要求的情况下，直接对已有执行结果重新评分，降低重复执行 Agent 和模型调用的成本。

同时也有利于区分模型自述成功、工具返回成功和真实业务结果成功。

#### Q9. 什么是 Outbox 模式？解决了什么问题？

Outbox 模式主要用于解决数据库写入与消息发布之间的双写一致性问题。

它将业务数据和待发布事件写入同一个数据库事务，保证两者共同提交或回滚。

事务提交后，由独立 Publisher 通过轮询或 CDC 将事件发送到消息队列，并记录发布状态。

由于发布重试可能产生重复消息，通常还需要通过消费者幂等、Inbox 和业务唯一约束保障最终业务效果。

#### Q10. Outbox 和 CDC 有什么区别？

Outbox 是一种可靠业务事件发布的架构设计，CDC 是一种捕获数据库数据变更的技术。

Outbox 通过数据库事务保存业务记录和待发布事件，而 CDC 可以从 WAL 或 Binlog 中提取数据变化。

两者可以结合使用，例如通过 CDC 监听 Outbox 表的新增事件，将其可靠传递到消息中间件。

也可以不使用 CDC，而通过后台轮询发布 Outbox 事件。

#### Q11. 如何设计一个支持故障恢复的 Agent 任务系统？

可以从任务持久化、可靠调度、执行所有权和结果核验四个方面进行设计。

任务持久化方面，通过 PostgreSQL 保存任务状态、请求参数及幂等标识。

可靠调度方面，通过 Outbox 和消息队列发布任务，并支持失败重试。

执行所有权方面，通过原子任务领取、Lease 和 Fencing Token 管理 Worker 的执行资格。

结果核验方面，持久化真实执行证据，在确认业务结果后提交最终状态，并在数据库提交成功后确认消息。

对于执行结果未知的外部操作，通过结果查询、幂等重试和补偿机制恢复。

#### Q12. 什么是 PostgreSQL RLS？如何实现多租户隔离？

RLS 是 PostgreSQL 提供的行级安全机制，可以根据数据库访问策略限制用户能够查询和修改的数据行。

在共享表的多租户架构中，可以通过 tenant_id 标识数据归属，并通过 RLS 策略限制应用角色只能访问当前授权租户的数据。

同时使用联合唯一约束和联合外键保证数据关联完整性，并在服务端完成身份认证和权限校验。

结合 Redis 的 Key 隔离、向量数据库的元数据过滤以及文件访问控制，可以形成完整的多租户数据隔离体系。

### 第四部分：PostgreSQL 七个阶段知识总览

至此，整个 PostgreSQL 课程完成。

```mermaid
flowchart TD
    n1["PostgreSQL + MySQL"]
    n2["01 SQL与数据库基础"]
    n1 --> n2
    n3["CRUD"]
    n2 --> n3
    n4["JOIN / GROUP BY"]
    n2 --> n4
    n5["子查询 / CTE"]
    n2 --> n5
    n6["窗口函数"]
    n2 --> n6
    n7["RETURNING"]
    n2 --> n7
    n8["UPSERT"]
    n2 --> n8
    n9["02 数据建模"]
    n1 --> n9
    n10["主键 / 外键 / 唯一约束"]
    n9 --> n10
    n11["三大范式"]
    n9 --> n11
    n12["一对多 / 多对多"]
    n9 --> n12
    n13["JSONB"]
    n9 --> n13
    n14["软删除"]
    n9 --> n14
    n15["多租户设计"]
    n9 --> n15
    n16["03 索引与查询优化"]
    n1 --> n16
    n17["B+树"]
    n16 --> n17
    n18["聚簇索引与回表"]
    n16 --> n18
    n19["联合索引"]
    n16 --> n19
    n20["覆盖索引"]
    n16 --> n20
    n21["GIN与部分索引"]
    n16 --> n21
    n22["EXPLAIN ANALYZE"]
    n16 --> n22
    n23["深分页与慢SQL"]
    n16 --> n23
    n24["04 事务与并发控制"]
    n1 --> n24
    n25["ACID"]
    n24 --> n25
    n26["隔离级别"]
    n24 --> n26
    n27["MVCC"]
    n24 --> n27
    n28["行锁 / 间隙锁"]
    n24 --> n28
    n29["乐观锁 / 悲观锁"]
    n24 --> n29
    n30["死锁"]
    n24 --> n30
    n31["SKIP LOCKED"]
    n24 --> n31
    n32["05 存储与可靠性"]
    n1 --> n32
    n33["Shared Buffers"]
    n32 --> n33
    n34["WAL / Checkpoint"]
    n32 --> n34
    n35["Redo / Undo / Binlog"]
    n32 --> n35
    n36["VACUUM"]
    n32 --> n36
    n37["主从复制"]
    n32 --> n37
    n38["备份与恢复"]
    n32 --> n38
    n39["06 Python数据库开发"]
    n1 --> n39
    n40["SQLAlchemy ORM / Core"]
    n39 --> n40
    n41["Engine / Session"]
    n39 --> n41
    n42["flush / commit"]
    n39 --> n42
    n43["AsyncSession"]
    n39 --> n43
    n44["FastAPI集成"]
    n39 --> n44
    n45["Alembic"]
    n39 --> n45
    n46["N+1与连接池"]
    n39 --> n46
    n47["07 Agent项目实战"]
    n1 --> n47
    n48["pgvector"]
    n47 --> n48
    n49["RAG数据一致性"]
    n47 --> n49
    n50["分层记忆"]
    n47 --> n50
    n51["执行证据与评测"]
    n47 --> n51
    n52["Outbox / Inbox"]
    n47 --> n52
    n53["RLS"]
    n47 --> n53
    n54["可靠任务系统"]
    n47 --> n54
```

#### 针对就业的最终学习优先级

| 知识模块 | 重要程度 | 掌握目标 |
|--------|--------|--------|
| SQL 与多表查询 | ★★★★★ | 笔试能够手写 |
| 索引与 B+ 树 | ★★★★★ | 能够解释原理与优化查询 |
| 事务、MVCC、锁 | ★★★★★ | 能够应对面试追问 |
| SQLAlchemy 与 FastAPI | ★★★★★ | 能够独立开发 |
| 幂等、状态机、任务领取 | ★★★★★ | 能够结合项目设计 |
| JSONB 与数据库建模 | ★★★★★ | PostgreSQL 项目特色 |
| WAL、Redo、Undo、Binlog | ★★★★☆ | 理解核心原理 |
| Outbox 与故障恢复 | ★★★★☆ | 综合系统设计 |
| pgvector 与向量索引 | ★★★★☆ | RAG 岗位重点 |
| VACUUM 与数据库维护 | ★★★★☆ | PostgreSQL 高频知识 |
| 复制、备份、高可用 | ★★★☆☆ | 熟悉基本原理 |
| 数据库内核与复杂集群 | ★★☆☆☆ | 暂时不深入 |

**下一步不再增加新的数据库教学章节，而是进行全课程查漏补缺与面试题整理。**

和之前 Redis 课程结束后的处理方式一样，将重点完成以下工作：

1. 检查七个阶段是否遗漏重要的 PostgreSQL、MySQL 和数据库通用知识。
2. 修正容易产生误解的技术表述，补充必要的面试追问。
3. 对所有章节的面试题进行去重、合并和分类。
4. 统一整理为结构化、适合直接面试表达的高频题库。
5. 单独提炼 PostgreSQL 与 MySQL 核心区别、SQL 手写题型和 Agent 项目专项面试题。

完成这一步后，关系型数据库就可以暂时结课，将学习重心转向其他就业核心技术。

2026/12/13 20:31:29 · gpt-6-2-thinking

我会先核对七章中容易遗漏或混淆的技术点，再把面试题按数据库通用原理、PostgreSQL/MySQL 差异、Python 工程开发和 Agent 系统设计重新归类，最后补充 SQL 手写题。

> **已搜索 3 个网站**
>
>
>
> 思考了 3m 45s

## 8. 高频面试题与查漏补缺

经过前面七个阶段的学习，我们已经覆盖了关系型数据库从基础 SQL 到 AI Agent 系统设计的主要知识。

结合你的求职方向，我认为现在没有必要继续深入数据库内核，而应该重点完成三件事：

- 补充之前遗漏的重要知识，修正容易产生误解的技术细节。
- 将 PostgreSQL 与 MySQL 的共同知识和差异化知识统一整理。
- 将之前各章节的面试题去重，形成可以直接用于面试复习的结构化题库。

本次整理分为五部分：知识查漏补缺、高频面试题、PostgreSQL 与 MySQL 对比、SQL 手写题、最终复习规划。

### 第一部分：七个阶段的知识查漏补缺

#### 一、整体课程覆盖情况

| 阶段 | 已覆盖的核心知识 | 值得补充的内容 |
|--------|--------|--------|
| SQL 基础 | CRUD、JOIN、CTE、窗口函数 | 视图、物化视图、窗口范围 |
| 数据建模 | 范式、约束、JSONB、多租户 | 序列、候选键、延迟约束 |
| 索引优化 | B+ 树、回表、联合索引、执行计划 | 索引合并、统计信息偏差 |
| 事务与锁 | ACID、MVCC、死锁、隔离级别 | 意向锁、咨询锁、事务重试 |
| 存储与日志 | WAL、VACUUM、复制、备份 | 事务 ID 回卷、组提交 |
| Python 工程 | ORM、Session、连接池、Alembic | Prepared Statement、批量写入、测试 |
| Agent 实战 | pgvector、Outbox、RLS、执行证据 | 分布式事务、跨系统一致性 |

下面只补充具有实际开发价值或者面试价值的内容。

#### 二、视图与物化视图

**重要程度：★★★★☆**

##### 1. 普通视图（View）

视图可以将一条复杂 SQL 封装为一个具有固定名称的逻辑查询对象。

例如 AgentHub 经常需要查询每个 Agent 的运行统计：

```sql
CREATE VIEW agent_statistics AS
SELECT
    agent_id,
    COUNT(*) AS total_runs,
    AVG(token_usage) AS avg_tokens
FROM agent_runs
GROUP BY agent_id;
```

后续可以直接查询：

```sql
SELECT *
FROM agent_statistics
WHERE agent_id = 1001;
```

普通视图主要保存查询定义，访问时仍然需要计算相应结果。

它的主要用途是封装复杂 SQL、简化重复查询和提供受控的数据访问接口。

##### 2. 物化视图（Materialized View）

物化视图会实际保存查询结果。

```sql
CREATE MATERIALIZED VIEW model_statistics AS
SELECT
    model_name,
    AVG(score) AS avg_score,
    AVG(latency_ms) AS avg_latency
FROM evaluation_results
GROUP BY model_name;
```

后续查询可以直接读取已经计算好的结果。

刷新物化视图：

```sql
REFRESH MATERIALIZED VIEW model_statistics;
```

满足唯一索引等条件时，还可以使用：

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY
model_statistics;
```

这样可以在刷新过程中继续提供读取服务。

| 对比 | 普通视图 | 物化视图 |
|--------|--------|--------|
| 是否保存查询结果 | 否 | 是 |
| 数据实时性 | 随底层查询结果变化 | 取决于刷新时间 |
| 查询性能 | 取决于原始 SQL | 通常适合复杂统计 |
| 是否占用结果存储空间 | 否 | 是 |
| PostgreSQL 支持 | 支持 | 支持 |
| MySQL 原生支持 | 支持 | 不提供同类原生物化视图 |

对于 AgentHub 的历史评测报表、每日 Token 统计和模型性能排行榜，可以考虑物化视图或者独立统计表。

#### 三、窗口函数的计算范围

**重要程度：★★★★☆**

第一阶段学习了排名函数，但窗口函数还有一个常见应用：累计值和移动平均。

##### 1. 累计 Token 消耗

```sql
SELECT
    agent_id,
    created_at,
    token_usage,

    SUM(token_usage) OVER (
        PARTITION BY agent_id
        ORDER BY created_at, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND CURRENT ROW
    ) AS cumulative_tokens

FROM agent_runs;
```

假设某个 Agent 的运行记录如下：

| 运行次数 | 本次 Token | 累计 Token |
|--------|--------|--------|
| 1 | 100 | 100 |
| 2 | 200 | 300 |
| 3 | 150 | 450 |
| 4 | 300 | 750 |

##### 2. 最近三次评测的移动平均

```sql
AVG(score) OVER (
    PARTITION BY model_name
    ORDER BY created_at, id
    ROWS BETWEEN 2 PRECEDING
             AND CURRENT ROW
)
```

窗口函数中的几个概念：

| 语法 | 含义 |
|--------|--------|
| PARTITION BY | 确定数据分组 |
| ORDER BY | 确定组内计算顺序 |
| ROWS | 按实际记录行划分窗口 |
| RANGE | 根据排序值及其范围划分窗口 |
| CURRENT ROW | 当前记录 |
| UNBOUNDED PRECEDING | 窗口起始位置 |

这类 SQL 在数据分析笔试、排行榜和模型性能统计中比较实用。

#### 四、序列（Sequence）与自增主键

**重要程度：★★★★☆**

PostgreSQL 的自增主键通常通过 Sequence 实现。

```sql
CREATE SEQUENCE task_id_seq;
```

获取下一个编号：

```sql
SELECT nextval('task_id_seq');
```

获取当前会话最近一次取得的编号：

```sql
SELECT currval('task_id_seq');
```

实际项目通常通过 Identity Column 自动管理相应序列：

```sql
id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
```

##### 为什么自增 ID 不一定连续？

例如：



```mermaid
flowchart TD
    n1["事务A获取ID 101 提交"]
    n2["事务B获取ID 102 回滚"]
    n3["事务C获取ID 103 提交"]
    n1 --> n2
    n2 --> n3
```



最终记录可能只有 101 和 103。

Sequence 已经分配出去的编号通常不会随着事务回滚而回收。

因此自增主键用于唯一标识记录，不应该直接作为任务数量、严格连续编号或事务提交顺序的依据。

##### 候选键、主键与超键

| 概念 | 含义 |
|--------|--------|
| 超键 | 能够唯一标识记录的字段集合 |
| 候选键 | 不包含多余字段的最小超键 |
| 主键 | 从候选键中选出的主要记录标识 |
| 备用键 | 未被选为主键的其他候选键 |

例如用户表中的非空唯一邮箱和用户 ID 都可以作为候选键，其中 ID 被选择为主键。

此外，PostgreSQL 支持部分约束延迟到事务提交时检查，例如可延迟外键约束。这适合存在循环引用或需要调整多条关联记录的场景，了解其用途即可。

#### 五、索引合并与优化器统计信息

**重要程度：★★★★☆**

##### 1. 多个单列索引能否代替联合索引？

假设存在两个单列索引：

```sql
CREATE INDEX idx_tenant ON agent_runs(tenant_id);

CREATE INDEX idx_status ON agent_runs(status);
```

查询：

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = 1001
  AND status = 'running';
```

PostgreSQL 可以通过 BitmapAnd 将两个索引的结果组合起来。



```mermaid
flowchart TD
    n1["tenant_id索引 匹配位置A"]
    n2["\"]
    n3["BitmapAnd 访问堆表"]
    n4["/"]
    n5["status索引 匹配位置B"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



MySQL 也存在 Index Merge 等索引合并机制。

但如果这种组合查询非常频繁，联合索引通常更值得考虑：

```sql
CREATE INDEX idx_tenant_status
ON agent_runs(tenant_id, status);
```

联合索引可以直接利用多个字段形成搜索范围，还可能进一步支持排序和覆盖查询。位图索引合并则通常会丢失原有索引顺序。

##### 2. 为什么优化器会错误估计查询成本？

假设查询条件为：

```sql
WHERE country = 'China'
  AND city = 'Nanjing'
```

两个字段实际上具有很强的相关性。

如果优化器按照两个条件相互独立进行估计，可能严重低估符合条件的数据量，进而选择不合适的 JOIN 或扫描方式。

PostgreSQL 支持扩展统计信息：

```sql
CREATE STATISTICS location_stats
    (dependencies, mcv)
ON country, city
FROM users;

ANALYZE users;
```

其用途是帮助优化器理解多个字段之间的相关性与常见值组合。

面试中重点记住：**执行计划不理想，不一定是索引缺失，也可能是统计信息不准确。**

#### 六、MySQL 意向锁与 PostgreSQL 咨询锁

**重要程度：★★★★☆**

##### 1. MySQL 意向锁

前面学习了共享锁、排他锁、记录锁、间隙锁和 Next-Key Lock，但没有专门讲意向锁。

InnoDB 中的意向锁属于表级锁，用来表明事务准备在表中的某些记录上获取相应行锁。

| 锁类型 | 含义 |
|--------|--------|
| IS | 意向共享锁 |
| IX | 意向排他锁 |
| S | 共享锁 |
| X | 排他锁 |

例如：



```mermaid
flowchart TD
    n1["事务A准备修改Row 1"]
    n2["获取表级IX锁"]
    n3["获取Row 1的X锁"]
    n1 --> n2
    n2 --> n3
```



当另一个事务需要获取整张表的排他锁时，可以先根据表级意向锁判断是否存在冲突，而不必遍历所有行锁。

多个事务可以同时持有 IX 锁，并分别更新不同的数据行。[[MySQL :: MySQL 8.4 Reference Manual :: 17.7.1 InnoDB Locking](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html?utm_source=chatgpt.com)]

##### 2. PostgreSQL 咨询锁（Advisory Lock）

咨询锁允许应用程序定义自己的锁标识，用于协调某些业务操作。

```sql
BEGIN;

SELECT pg_advisory_xact_lock(1001);

-- 执行需要互斥协调的数据库业务操作

COMMIT;
```

这里锁定的是应用自行定义的标识 `1001`，而不是某一条数据库记录。

还可以尝试获取锁而不进行等待：

```sql
SELECT pg_try_advisory_xact_lock(1001);
```

典型应用包括同一知识库索引发布的互斥控制、短时间维护任务和跨多张表的业务协调。

| 对比 | 行锁 | 咨询锁 | Redis 锁 |
|--------|--------|--------|--------|
| 锁定对象 | 数据记录 | 自定义业务标识 | Redis Key |
| 协调范围 | 同一数据库 | 同一数据库 | 跨服务共享 Redis |
| 自动保护数据库记录 | 是，按锁语义 | 否，需要业务遵守协议 | 否，需要业务遵守协议 |
| 生命周期 | 事务级 | 事务级或会话级 | TTL、主动释放 |

咨询锁是 PostgreSQL 提供的一种实用协调机制，但长时间 Agent 执行仍然更适合采用短事务、Lease 和 Fencing Token。

#### 七、Prepared Statement：预编译语句

**重要程度：★★★★☆**

数据库执行 SQL 通常经历：



```mermaid
flowchart TD
    n1["SQL解析"]
    n2["语义分析"]
    n3["查询规划"]
    n4["执行"]
    n5["返回结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



如果频繁执行结构相同、参数不同的 SQL，可以利用 Prepared Statement 减少部分重复处理开销。

```sql
PREPARE get_agent(BIGINT) AS
SELECT *
FROM agents
WHERE id = $1;
```

执行：

```sql
EXECUTE get_agent(1001);
EXECUTE get_agent(1002);
```

##### 参数化查询与预编译有什么区别？

| 概念 | 核心作用 |
|--------|--------|
| 参数化查询 | 将 SQL 结构与参数值分离 |
| Prepared Statement | 复用已准备的 SQL 语句及相关处理结果 |
| SQLAlchemy 编译缓存 | 减少应用侧 SQL 表达式重复编译开销 |
| Redis 查询缓存 | 直接缓存业务查询结果 |

它们分别作用于不同的层次。

PostgreSQL 可以根据具体情况选择通用执行计划（Generic Plan）或针对参数生成的定制计划（Custom Plan）。

当不同参数对应的数据量差异很大时，通用计划不一定是最优方案。

#### 八、事务 ID 回卷与组提交

**重要程度：★★★☆☆**

##### 1. 事务 ID 回卷（Transaction ID Wraparound）

PostgreSQL 使用事务 ID 参与元组版本的可见性判断。

传统普通事务 ID 使用有限的 32 位空间，长期运行后需要循环使用。

如果非常旧的事务 ID 没有得到适当处理，就可能影响新旧版本的判断。

因此 VACUUM 还承担 Freeze（冻结）工作，将足够旧且已经提交的元组版本处理为长期可见状态，避免事务 ID 回卷影响数据正确性。[[PostgreSQL: Documentation: 19: 24.1. Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html?utm_source=chatgpt.com)]

##### 2. Group Commit：组提交

如果多个事务几乎同时提交，可以通过一次日志同步操作满足多个事务的持久化需求。



```mermaid
flowchart TD
    n1["事务A ─┐"]
    n2["事务B ─┼ WAL / Redo Log 一次同步刷盘"]
    n3["事务C ─┘"]
    n1 --> n2
    n2 --> n3
```



组提交可以减少高并发环境中的磁盘同步次数，提高事务吞吐量。

PostgreSQL 的 WAL 和 MySQL 的事务日志体系都包含类似的批量提交优化思想。

#### 九、数据库批量操作与测试

**重要程度：★★★★☆**

##### 1. 批量写入

假设需要导入 10 万条评测结果。

逐条执行 INSERT 并提交事务，会产生大量网络通信和事务提交开销。

常见的优化方式如下：

| 方式 | 特点 |
|--------|--------|
| 逐条 INSERT + COMMIT | 开销较大 |
| 同一事务内批量 INSERT | 减少事务提交次数 |
| SQLAlchemy 批量操作 | 减少 ORM 对象管理开销 |
| PostgreSQL COPY | 适合大规模数据导入 |

SQLAlchemy 批量插入示例：

```python
from sqlalchemy import insert

rows = [
    {"run_id": 1, "score": 0.85},
    {"run_id": 1, "score": 0.92},
    {"run_id": 1, "score": 0.78}
]

async with session.begin():
    await session.execute(
        insert(EvaluationResult),
        rows
    )
```

对于离线评测数据集和大规模历史记录导入，还可以使用 PostgreSQL 的 `COPY`。[[PostgreSQL: Documentation: 18: COPY](https://www.postgresql.org/docs/18/sql-copy.html?utm_source=chatgpt.com)]

##### 2. 数据库测试

对于使用 PostgreSQL 的项目，建议区分三种测试。

| 测试类型 | 测试目标 |
|--------|--------|
| 单元测试 | Service 业务逻辑、参数处理 |
| 集成测试 | 真实 SQL、约束、事务、ORM 行为 |
| 并发与故障测试 | 幂等、任务竞争、事务失败、恢复 |

可以通过 pytest fixture 管理测试数据库、初始化测试数据以及测试结束后的资源清理。

对于 AgentHub 中的 PostgreSQL 特色功能，例如 JSONB、GIN、RLS、SKIP LOCKED 和 MVCC，应该使用真实 PostgreSQL 进行集成测试。

SQLite 可以用于部分轻量测试，但两者的类型系统、锁机制、并发控制与 SQL 特性存在差异。

这也是为什么后端项目经常使用 Docker 或 Testcontainers 启动临时数据库进行集成测试。

#### 十、分布式事务与最终一致性

**重要程度：★★★★★**

虽然前面已经学习了 Outbox，但还需要建立更完整的分布式事务认知。

##### 1. 本地事务与分布式事务

本地事务发生在同一个数据库事务范围内。

```text
PostgreSQL事务
    ├── 创建任务
    ├── 扣减额度
    └── 保存Outbox事件

统一提交或回滚
```

而分布式业务可能涉及多个独立系统。

```mermaid
flowchart TD
    n1["创建Agent任务"]
    n2["PostgreSQL写入任务"]
    n1 --> n2
    n3["Redis发布消息"]
    n1 --> n3
    n4["Qdrant更新向量"]
    n1 --> n4
    n5["外部API创建工单"]
    n1 --> n5
```

这些操作无法直接通过一个普通 PostgreSQL 事务统一提交。

##### 2. 常见解决方案

| 方案 | 核心思想 | 适用场景 |
|--------|--------|--------|
| 2PC | 准备阶段、提交阶段协调多个参与者 | 支持事务协调的资源 |
| TCC | Try、Confirm、Cancel | 需要资源预留的业务 |
| Saga | 多个本地事务与补偿操作 | 长流程、跨服务业务 |
| Outbox | 本地事务保存待发布事件 | 数据库与消息队列一致性 |
| 幂等与重试 | 保证重复执行的业务效果 | 异步任务、外部工具 |
| 对账与补偿 | 检查实际状态并修复差异 | 跨数据库、外部服务同步 |

##### 3. Saga 与补偿事务

例如一个 Agent 执行以下业务：



```mermaid
flowchart TD
    n1["预留用户额度"]
    n2["创建外部工单"]
    n3["发送通知"]
    n1 --> n2
    n2 --> n3
```



如果工单创建失败，可以通过补偿操作释放已经预留的额度。



```mermaid
flowchart TD
    n1["正向操作："]
    n2["预留额度 创建工单 发送通知"]
    n3["补偿操作："]
    n4["释放额度 撤销工单"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



补偿是一个新的业务操作，而不是数据库内部的 ROLLBACK。

例如已经发送的邮件无法通过数据库回滚收回，只能根据业务设计进行后续处理。

对于 AgentHub，最实用的组合仍然是：



本地事务 + Outbox / Inbox + 幂等执行 + 状态机 + 结果核验 + 对账与补偿



#### 十一、数据库事务失败后的重试

前面虽然介绍过事务异常，但需要系统区分哪些异常值得重试。

| 异常 | PostgreSQL SQLSTATE | 处理策略 |
|--------|--------|--------|
| 唯一约束冲突 | 23505 | 查询已有记录或返回冲突 |
| 外键约束冲突 | 23503 | 修正业务数据 |
| 序列化失败 | 40001 | 回滚并重试整个事务 |
| 死锁 | 40P01 | 回滚并有限重试 |
| 获取锁失败 | 55P03 | 根据业务决定重试 |
| 查询取消 | 57014 | 检查超时与取消原因 |
| 连接中断 | 08 类错误 | 重连、确认事务结果 |

对于 Serializable 隔离级别，序列化失败属于预期的并发冲突处理机制，应用应当具备整个事务重新执行的能力。[[PostgreSQL: Documentation: 18: 13.2. Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html?utm_source=chatgpt.com)]

尤其需要注意提交阶段连接断开的问题：



```mermaid
flowchart TD
    n1["应用发送COMMIT"]
    n2["数据库提交成功"]
    n3["× 网络中断"]
    n4["应用没有收到响应"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



此时事务结果属于 UNKNOWN。

对于创建任务、扣减额度等非幂等操作，应根据业务唯一标识重新查询数据库，确认操作是否已经完成，再决定是否重试。

这一点与之前学习的 Redis 命令超时、Agent 工具执行超时具有完全相同的故障处理思想。

#### 十二、前七章中需要修正和明确的知识

这里统一校准一些面试中容易被追问的技术细节。

| 知识点 | 更准确的理解 |
|--------|--------|
| SQL 原子更新 | 单条 UPDATE 可以解决对应记录的更新竞争；跨记录业务约束需要额外控制 |
| ACID 一致性 | 数据库约束与正确的业务逻辑共同保障 |
| MVCC | 减少普通读写之间的阻塞，写写冲突仍需要锁 |
| PostgreSQL RR | 可以避免幻读，但可能出现写偏斜；并发更新也可能导致事务失败 |
| MySQL RR | 快照读与锁定读采用不同机制，需要分别讨论 |
| 主键自增 | 保证标识分配，不保证连续性和提交顺序 |
| 外键索引 | PostgreSQL 不会自动为引用方外键创建索引 |
| UNIQUE 与 NULL | PostgreSQL 默认允许多个 NULL，可通过 NULLS NOT DISTINCT 调整 |
| 联合索引 | 最左前缀影响扫描效率，不是绝对的索引使用开关 |
| 覆盖索引 | PostgreSQL 仍需结合 MVCC 可见性判断是否访问堆表 |
| VACUUM | 通常回收可复用空间，而非直接缩小整个表文件 |
| JSONB 更新 | 逻辑上的局部更新可能产生新的物理数据版本 |
| UPSERT | 保证相应插入或冲突更新语义，累加型 UPSERT 本身并不幂等 |
| ORM flush | SQL 已发送，但事务尚未正式提交 |
| ORM rollback | 除回滚事务外，还会影响 Session 中的对象状态 |
| FOR UPDATE SKIP LOCKED | 提升并发任务领取能力，不保证严格 FIFO |
| Fencing Token | 必须由实际写入资源校验才能拒绝旧执行者 |
| Outbox | 保障业务记录与待发布事件原子保存，需要可靠发布和消费机制配合 |
| RLS | 超级用户和 BYPASSRLS 角色可以绕过，需要正确绑定租户身份 |
| ANN 向量召回率 | 与真实相关文档的 RAG Recall 属于不同指标 |

上述约束、事务隔离、覆盖索引和 Session 行为均可以在 PostgreSQL、MySQL InnoDB 及 SQLAlchemy 的官方文档中进一步核对。[[PostgreSQL: Documentation: 19: 5.5. Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html?utm_source=chatgpt.com); [PostgreSQL: Documentation: 18: 11.9. Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html?utm_source=chatgpt.com); [MySQL :: MySQL 8.4 Reference Manual :: 17.7.2.1 Transaction Isolation Levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html?utm_source=chatgpt.com); [Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html?utm_source=chatgpt.com)]

到这里，知识补充基本结束。接下来的题库将不再按照原来的教学顺序组织，而是按照面试知识体系进行分类。

### 第二部分：数据库高频面试题与结构化回答

前七个阶段累计讲解了超过 100 道面试题，其中存在不少内容重叠。

这里统一去重、合并，并补充新的高价值问题，整理为 **60 道核心面试题**。

| 模块 | 题目数量 | 学习优先级 |
|--------|--------|--------|
| SQL 基础与数据建模 | 8 | P0 |
| 索引与查询优化 | 12 | P0 |
| 事务、锁与 MVCC | 13 | P0 |
| 存储、日志与高可用 | 8 | P1 |
| SQLAlchemy 与 Python 工程 | 10 | P0 |
| Agent 与综合系统设计 | 9 | P0 |
| **合计** | **60** |  |

P0 表示需要能够独立回答并应对常见追问，P1 表示需要理解核心原理。

### 模块一：SQL 基础与数据建模

#### Q01. PostgreSQL 和 MySQL 有什么区别？

PostgreSQL 和 MySQL 都是成熟的关系型数据库，主要区别体现在功能特性、存储结构和并发控制三个方面。

功能方面，PostgreSQL 提供 JSONB、丰富的索引类型、RLS、物化视图以及 pgvector 等扩展能力。

存储方面，PostgreSQL 采用堆表组织数据，MySQL InnoDB 使用聚簇索引组织数据。

并发控制方面，PostgreSQL 通过堆表中的元组版本实现 MVCC，默认隔离级别为 RC；MySQL InnoDB 通过 Undo Log 和 Read View 实现 MVCC，默认隔离级别为 RR。

对于 AI Agent 项目，PostgreSQL 在动态数据建模、复杂统计查询和向量检索扩展方面具有较好的适用性。

#### Q02. 主键、唯一键、外键有什么区别？

主键用于唯一标识一条记录，具有唯一且非空的特点，每张表最多拥有一个主键约束。

唯一键用于保证业务字段或字段组合不重复，一张表可以拥有多个唯一约束。

外键用于建立数据表之间的引用关系，保证关联数据的完整性。

实际开发中通常使用自增 ID 或 UUID 作为主键，使用 UNIQUE 保证业务唯一性，使用 FOREIGN KEY 维护关联关系。

#### Q03. 数据库三大范式是什么？为什么需要反范式设计？

第一范式要求属性值符合原子性要求。

第二范式要求非主属性完全依赖候选键，消除部分依赖。

第三范式进一步消除不必要的传递依赖。

数据库范式主要用于减少数据冗余，避免插入异常、更新异常和删除异常。

反范式设计则是有目的地增加数据冗余，以减少 JOIN、重复计算或保留历史快照。实际项目通常先进行规范化设计，再根据明确的性能需求和业务场景进行反范式优化。

#### Q04. 自增 ID 和 UUID 有什么区别？

自增整数 ID 具有存储空间较小、索引局部性较好、查询和调试方便等特点，适合普通业务实体。

UUID 可以由不同服务独立生成，适合分布式任务和跨系统资源标识。

随机 UUID 可能增加 B-tree 索引插入成本，UUIDv7 等具有时间排序特性的方案可以改善索引局部性。

选型需要综合考虑索引成本、数据规模和分布式标识生成需求。

#### Q05. JSON 和 JSONB 有什么区别？什么时候使用 JSONB？

JSON 保存原始 JSON 文本，可以保留空白、键顺序等文本特征。

JSONB 将数据解析为二进制化结构，写入时需要额外转换，但通常具有更好的查询能力，并支持 GIN 等索引。

实际项目中，结构稳定、需要关联和约束的数据适合独立关系型字段；动态工具参数、模型配置、运行元数据和配置快照适合 JSONB。

#### Q06. SQL 的逻辑执行顺序是什么？

主要逻辑顺序是：



```mermaid
flowchart TD
    n1["FROM / JOIN / ON"]
    n2["WHERE"]
    n3["GROUP BY"]
    n4["HAVING"]
    n5["窗口函数"]
    n6["SELECT"]
    n7["DISTINCT"]
    n8["ORDER BY"]
    n9["LIMIT / OFFSET"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



这一顺序决定了各子句可以使用哪些数据。例如 WHERE 不能直接使用当前查询层的聚合结果，而 HAVING 可以；ORDER BY 通常可以使用 SELECT 定义的别名。

实际物理执行顺序由查询优化器决定。

#### Q07. JOIN、子查询、CTE 和窗口函数分别适用于什么场景？

JOIN 主要用于根据关联条件组合不同表的数据。

子查询用于在一条 SQL 中嵌套其他查询，适合存在性判断、条件筛选和中间计算。

CTE 用于将复杂 SQL 拆分为具有明确名称的逻辑步骤，提高可读性。

窗口函数用于在保留原始数据行的同时完成排名、分组统计、累计计算和移动平均。

这些机制可以组合使用，例如先通过 CTE 完成数据聚合，再通过窗口函数生成排行榜。

#### Q08. DELETE、TRUNCATE 和 DROP 有什么区别？

DELETE 用于删除指定记录，支持 WHERE 条件，并保留表结构。

TRUNCATE 用于快速清空整张表，通常不逐行删除，保留表结构，但会涉及较强的锁。

DROP 用于删除整个数据库对象。

PostgreSQL 中常见的这三种表操作均可以参与事务回滚；MySQL 中 TRUNCATE 和 DROP TABLE 通常涉及隐式事务提交。

### 模块二：索引与查询优化

#### Q09. 什么是索引？索引有什么优缺点？

索引是一种辅助数据库快速定位数据的数据结构，通过额外存储索引信息减少查询时需要访问的数据量。

其优势是提高条件查询、排序、范围查询和关联查询效率，并支持唯一性约束。

其代价是增加存储空间、写入开销和维护成本。

因此索引应该围绕高频查询进行设计，而不是为所有字段建立索引。

#### Q10. 为什么数据库索引通常采用 B+ 树，而不是红黑树或哈希表？

主要考虑磁盘 I/O、树高度和查询能力。

B+ 树采用多路平衡结构，一个节点可以保存大量索引项，因此树的高度较低，可以减少页面访问次数。

其内部节点主要保存索引关键字，叶子节点有序连接，适合范围查询和排序。

红黑树分支数量较少，通常需要更多层级访问；哈希表虽然适合等值查询，但缺乏有序结构。

因此 B+ 树更适合关系型数据库的综合查询需求。

#### Q11. B 树和 B+ 树有什么区别？

B 树的内部节点和叶子节点均可以保存数据或数据定位信息。

B+ 树的内部节点主要保存搜索关键字和子节点指针，数据或定位信息集中于叶子节点。

B+ 树叶子节点通常按照关键字顺序连接，具有较高的分支数量和较好的范围遍历能力。

因此关系型数据库普遍采用 B+ 树类结构实现普通有序索引。

#### Q12. 什么是聚簇索引和非聚簇索引？

聚簇索引将表数据与索引结构组织在一起，叶子节点保存完整数据行。

MySQL InnoDB 通常使用主键作为聚簇索引，二级索引叶子节点保存索引字段和主键值。

PostgreSQL 则采用堆表结构，主键索引和普通索引都与表数据分开存储，通过 TID 定位元组。



```mermaid
flowchart TD
    n1["MySQL二级索引："]
    n2["索引 主键 聚簇索引中的完整记录"]
    n3["PostgreSQL索引："]
    n4["索引 TID 堆表中的元组"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



#### Q13. 什么是回表、覆盖索引和索引条件下推？

回表是指 MySQL 通过二级索引定位主键后，再访问聚簇索引获取其他字段的过程。

覆盖索引通过将查询需要的字段包含在索引中，尽可能直接返回查询结果。

索引条件下推则将可以通过索引字段判断的条件提前执行，只对符合条件的记录进行回表。

两种优化的区别是：覆盖索引尽可能消除回表，索引条件下推减少回表次数。

PostgreSQL 可以通过 Index Only Scan 和 Visibility Map 减少堆表访问。

#### Q14. 什么是联合索引和最左前缀原则？

联合索引由多个字段共同组成，索引数据按照字段定义顺序进行排序。

例如索引 `(a, b, c)` 首先按照 a 排序，再按照 b 和 c 排序。

因此查询通常需要利用前导字段条件，才能有效缩小索引扫描范围。

最左前缀原则本质上来自联合 B-tree 的有序结构。缺少前导字段时，数据库仍可能通过跳跃扫描、全索引扫描等方式利用索引。

#### Q15. 如何设计联合索引？遇到范围查询怎么办？

联合索引设计主要考虑高频过滤条件、范围查询、排序和索引复用需求。

通常将等值过滤字段放在前面，再根据业务需求组织范围查询字段和排序字段。

遇到范围条件后，后续字段通常难以进一步形成连续扫描区间，但仍然可以用于索引层过滤。

例如：

```sql
WHERE tenant_id = 1
  AND agent_id = 2
  AND created_at >= :start_time
ORDER BY created_at DESC
```

可以考虑：

```sql
(tenant_id, agent_id, created_at DESC)
```

最终通过执行计划验证效果。

#### Q16. 哪些情况会导致索引无法有效使用？

常见原因包括索引字段上的函数计算、不合适的类型转换、前导模糊匹配、联合索引前导条件缺失，以及查询匹配数据比例过高。

解决方式包括改写查询、建立表达式索引、调整联合索引和使用适合查询类型的特殊索引。

另外，统计信息不准确也可能导致优化器错误选择执行计划。

判断索引是否有效，最终应以 EXPLAIN 和实际执行成本为依据。

#### Q17. 为什么已经建立索引，数据库仍然进行全表扫描？

因为数据库采用基于成本的查询优化机制。

如果查询需要返回大部分数据，通过索引定位后再访问数据表可能产生大量随机页面访问，成本反而高于顺序扫描。

小表、过滤能力较弱的条件和不准确的统计信息，也可能使优化器选择全表扫描。

索引提供的是可选访问路径，数据库会根据估计成本选择执行方式。

#### Q18. PostgreSQL 有哪些索引类型？

| 索引 | 适用场景 |
|--------|--------|
| B-tree | 等值、范围、排序 |
| Hash | 等值查询 |
| GIN | JSONB、数组、全文检索 |
| GiST | 空间数据、范围数据等 |
| SP-GiST | 特定空间分区搜索 |
| BRIN | 大规模且与物理位置相关的数据 |
| HNSW / IVFFlat | pgvector 近似向量检索 |

其中 B-tree 是普通业务查询的默认选择，GIN 对 AI Agent 的 JSONB 参数和全文检索尤其实用，BRIN 适合不断追加的大规模时间日志。

#### Q19. EXPLAIN、EXPLAIN ANALYZE 与 JOIN 执行算法是什么？

EXPLAIN 用于查看优化器生成的预计执行计划。

EXPLAIN ANALYZE 会实际执行 SQL，并提供真实耗时、输出行数和循环次数。结合 BUFFERS，可以进一步分析页面访问情况。

常见 JOIN 算法包括 Nested Loop、Hash Join 和 Merge Join。

Nested Loop 适合较小外表及具有索引的内表；Hash Join 适合大规模等值连接；Merge Join 适合有序输入。

优化器会根据数据规模、索引、排序和内存成本选择执行方式。

#### Q20. 如何排查慢 SQL？如何解决深分页？

慢 SQL 排查可以分为四步。

第一，通过 pg_stat_statements 或慢查询日志定位高频、高耗时 SQL，同时检查连接池和锁等待。

第二，通过执行计划分析扫描方式、实际行数、JOIN、排序和页面访问。

第三，根据原因调整索引、改写 SQL、更新统计信息或减少查询数据量。

第四，通过对照实验验证延迟、吞吐量及资源开销。

对于深分页，可以使用排序字段和唯一 ID 实现键集分页：

```sql
WHERE (created_at, id) < (:time, :id)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

通过索引直接定位下一页开始的位置，减少 OFFSET 带来的无效扫描。

### 模块三：事务、锁与 MVCC

这是数据库面试最重要的一个模块，需要掌握到能够解释完整并发过程的程度。

#### Q21. 什么是数据库事务？ACID 如何理解？

事务是由一个或多个数据库操作组成的逻辑工作单元。

ACID 分别表示：

| 特性 | 含义 |
|--------|--------|
| 原子性 | 事务整体提交或回滚 |
| 一致性 | 数据满足完整性约束和业务规则 |
| 隔离性 | 并发事务符合相应隔离语义 |
| 持久性 | 已提交的数据能够在故障后恢复 |

数据库通过事务状态管理、约束、MVCC、锁和持久化日志等机制共同实现这些特性。

#### Q22. 什么是脏读、不可重复读、幻读和更新丢失？

脏读是读取到其他事务尚未提交的数据。

不可重复读是同一事务重复读取同一记录时，因其他事务修改并提交而得到不同结果。

幻读是同一事务重复执行范围查询时，满足条件的记录集合发生变化。

更新丢失是多个事务根据相同旧值进行更新，后一次更新覆盖前一次更新。

前面三类主要涉及并发读取的隔离语义，更新丢失则涉及并发写入的正确性。

#### Q23. 数据库有哪些事务隔离级别？

| 隔离级别 | 脏读 | 不可重复读 | 幻读 |
|--------|--------|--------|--------|
| Read Uncommitted | 可能 | 可能 | 可能 |
| Read Committed | 避免 | 可能 | 可能 |
| Repeatable Read | 避免 | 避免 | SQL 标准允许 |
| Serializable | 避免 | 避免 | 避免 |

PostgreSQL 默认使用 Read Committed，MySQL InnoDB 默认使用 Repeatable Read。

PostgreSQL 的 RR 通过快照隔离可以避免幻读，但仍可能出现写偏斜等序列化异常。

#### Q24. 什么是 MVCC？为什么需要 MVCC？

MVCC 是多版本并发控制技术，通过保留数据的多个版本，使不同事务根据自己的快照读取对应的可见版本。

其核心组成包括数据版本、事务 ID、快照、可见性判断和历史版本清理机制。

MVCC 使普通读取能够与数据写入并发执行，减少读写之间的锁竞争，同时为不同事务隔离级别提供支持。

#### Q25. PostgreSQL 和 MySQL 如何实现 MVCC？

PostgreSQL 将多个元组版本保存在堆表中，通过 xmin、xmax、事务状态和 Snapshot 判断数据版本的可见性，历史版本由 VACUUM 清理。

MySQL InnoDB 使用 DB_TRX_ID、DB_ROLL_PTR、Undo Log 和 Read View 管理数据版本。当前版本不可见时，可以通过 Undo 版本链重建历史数据，最终由 Purge 清理不再需要的版本。

两者的核心思想相同，主要区别在于历史版本的存储与管理方式。

#### Q26. RC 和 RR 的核心区别是什么？快照什么时候建立？

RC 与 RR 的核心区别在于普通一致性读取使用快照的时机。

RC 通常为每次查询建立新快照，因此后续查询可以看到其他事务新提交的数据。

RR 通常在事务内复用首次相关查询建立的快照，使重复读取能够保持一致的数据视图。

PostgreSQL 在 RR 下遇到并发修改冲突时，可能中止事务并要求重新执行；MySQL 则需要进一步区分普通快照读和锁定读。

#### Q27. MySQL 的快照读和当前读有什么区别？

快照读通过 MVCC 读取符合 Read View 的数据版本，典型操作是普通 SELECT。

当前读则根据当前锁定语义获取数据，并对相关记录加锁，典型操作包括 SELECT FOR UPDATE、UPDATE 和 DELETE。

在 InnoDB 的 RR 隔离级别下，两种读取方式可能看到不同的数据状态。

快照读主要提高读取并发能力，当前读主要用于需要锁定数据并进行业务修改的场景。

#### Q28. 什么是行锁、表锁、意向锁、间隙锁和 Next-Key Lock？

行锁用于控制具体记录的冲突访问。

表锁用于控制整张表上的相关操作。

意向锁是 InnoDB 的表级锁，用于表明事务准备获取相应类型的行锁。

间隙锁主要用于阻止其他事务在索引区间内插入新记录。

Next-Key Lock 是记录锁与其前方间隙锁的组合，同时保护已有记录和相邻插入区间。

PostgreSQL 与 MySQL 的锁体系不同，间隙锁和 Next-Key Lock 主要属于 InnoDB 面试知识。

#### Q29. PostgreSQL 和 MySQL 如何解决幻读？MVCC 能替代锁吗？

PostgreSQL 的 RR 通过事务快照保持普通查询结果一致，在 Serializable 下还通过 SSI 检测可能产生序列化异常的事务依赖。

MySQL InnoDB 在 RR 下通过 Read View 保持普通快照读的一致性，通过间隙锁和 Next-Key Lock 保护锁定查询涉及的范围。

MVCC 主要解决版本可见性和普通读写并发问题，多个事务同时修改同一记录时，仍然需要锁协调写入。

#### Q30. 乐观锁和悲观锁有什么区别？

悲观锁在操作前锁定资源，例如 SELECT FOR UPDATE，适合并发冲突较多或涉及多步骤数据库操作的场景。

乐观锁读取时不提前锁定资源，在更新时通过版本号或旧值条件判断数据是否已被其他事务修改。

```sql
UPDATE agents
SET version = version + 1,
    name = :new_name
WHERE id = :id
  AND version = :expected_version;
```

乐观锁适合冲突较少、允许失败重试的业务。

#### Q31. 什么是死锁？如何避免死锁和长事务？

死锁是多个事务分别持有其他事务需要的资源，并形成循环等待。

数据库通常通过死锁检测中止其中一个事务，使其他事务继续执行。

可以通过统一资源访问顺序、优化索引、缩短事务持续时间和有限重试降低影响。

长事务还会长期占用连接和锁，并可能阻止 MVCC 历史版本清理。因此 Agent 项目中的模型调用、外部 API 和长时间工具执行应该放在数据库短事务之外。

#### Q32. 如何防止更新丢失和写偏斜？

更新丢失可以通过原子 UPDATE、悲观锁或基于版本号的乐观锁解决。

写偏斜涉及多个事务分别修改不同记录，但共同违反某个跨记录业务约束。

对于写偏斜，可以通过锁定共同资源、合适的数据库约束或者 Serializable 隔离级别解决。

PostgreSQL 的 Serializable 通过 SSI 检测危险的事务读写依赖，并在必要时中止事务，由应用重试。

#### Q33. 如何通过数据库实现并发任务领取？

对于指定任务，可以通过原子条件 UPDATE 将待执行状态修改为运行状态。

对于任务队列，可以通过：

```sql
SELECT id
FROM tasks
WHERE status = 'pending'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

跳过已经被其他 Worker 锁定的记录，在同一事务内更新任务状态。

对于耗时任务，再结合执行租约、Fencing Token 和失败重试，实现 Worker 宕机恢复以及旧执行者写入防护。

### 模块四：存储、日志与高可用

#### Q34. 什么是 Buffer Pool、Shared Buffers 和脏页？

Shared Buffers 是 PostgreSQL 的共享数据页缓冲区，Buffer Pool 是 MySQL InnoDB 的数据页缓冲池。

它们用于在内存中缓存经常访问的数据页和索引页，减少磁盘 I/O。

脏页是指内存中已经发生修改，但相应磁盘数据页尚未同步的页面。

数据库通过延迟刷盘合并多次修改，并利用 WAL 或 Redo Log 保证崩溃后的数据恢复能力。

#### Q35. PostgreSQL 为什么需要 WAL？Checkpoint 有什么作用？

WAL 是预写日志机制，要求修改后的数据页持久化之前，先保证相应日志已经持久化。

这样事务提交时不需要立即刷出全部脏页，可以通过顺序日志写入降低提交成本，并支持崩溃恢复。

Checkpoint 通过持久化相关数据页并记录恢复起点，减少数据库重启时需要重放的历史 WAL 范围。

两者共同保障数据库持久化和故障恢复效率。

#### Q36. MySQL 的 Redo Log、Undo Log 和 Binlog 有什么区别？

| 日志 | 核心作用 |
|--------|--------|
| Redo Log | 恢复尚未刷盘的数据页修改 |
| Undo Log | 事务回滚与 MVCC 历史版本 |
| Binlog | 主从复制、增量恢复和 CDC |

Redo Log 和 Undo Log 属于 InnoDB 存储引擎，Binlog 属于 MySQL Server 层。

PostgreSQL 通过 WAL 支持崩溃恢复、复制和时间点恢复，并通过堆表元组版本及事务状态实现相应的回滚和 MVCC 语义。

#### Q37. MySQL 为什么需要两阶段提交？

因为 Redo Log 和 Binlog 分别属于存储引擎层与 Server 层，两者都需要正确反映事务提交状态。

如果两种日志分别独立提交，在中间阶段发生宕机，就可能出现主库恢复结果与 Binlog 记录不一致的情况。

MySQL 通过 Redo Prepare、Binlog 写入和 Redo Commit 等阶段协调提交，并在崩溃恢复时根据持久化的事务信息决定提交或回滚。

其核心目的是保证存储引擎事务与 Binlog 的一致性。

#### Q38. PostgreSQL 为什么需要 VACUUM 和 Autovacuum？

PostgreSQL 采用多元组版本实现 MVCC，更新和删除操作可能产生不再需要的历史版本。

VACUUM 用于清理历史版本、回收可复用空间、维护可见性映射并防止事务 ID 回卷。

Autovacuum 则根据数据修改和事务 ID 使用情况自动执行 VACUUM 与 ANALYZE。

VACUUM FULL 可以通过重写表缩小文件，但需要强排他锁，业务影响较大。

#### Q39. 数据库如何实现主从复制和读写分离？

PostgreSQL 主要通过 WAL 流复制将数据变化同步至备用节点，MySQL 通常通过 Binlog 实现复制。

异步复制具有较低提交延迟，但可能存在复制延迟和故障时的数据丢失。

同步复制通过等待指定从库确认提高可靠性，但增加提交开销。

读写分离将写请求交给主库，将部分读请求交给从库。对于写后读和关键业务状态查询，可以访问主库或等待从库达到指定复制进度。

#### Q40. 什么是 CDC？物理复制与逻辑复制有什么区别？

物理复制同步数据库底层存储变化，主要用于建立高可用备用节点。

逻辑复制同步 INSERT、UPDATE、DELETE 等具有业务意义的数据变化，可以选择特定数据表。

CDC 是将数据库变化转换为外部系统可消费事件的技术，PostgreSQL 通常通过 WAL 逻辑解码实现，MySQL 通常基于 Binlog 实现。

常见应用包括缓存失效、搜索索引更新和事件驱动架构。

#### Q41. 持久化、备份、高可用、分区和分库分表有什么区别？

持久化解决数据库重启后的数据恢复问题。

备份解决误删除、逻辑错误和灾难恢复问题。

高可用通过复制、故障检测和节点切换减少业务中断。

表分区将逻辑表拆分为多个物理分区，便于大型表查询、归档和管理。

分库分表通过多个数据节点扩展存储容量与读写能力，但需要承担跨分片事务、路由和数据迁移等复杂度。

### 模块五：SQLAlchemy 与 Python 后端工程

这个模块对于你的就业方向非常重要，尤其是 Agent 开发、AI 应用开发和 Python 后端岗位。

#### Q42. 什么是 ORM？SQLAlchemy Core 和 ORM 有什么区别？

ORM 是对象关系映射技术，通过建立 Python 对象与数据库记录之间的映射，提高数据库业务开发效率。

SQLAlchemy Core 提供 SQL 表达式构建、数据库连接和执行能力。

ORM 建立在 Core 之上，进一步提供对象映射、关系管理、对象状态跟踪和工作单元机制。

通常使用 ORM 完成普通业务开发，使用 Core 或原生 SQL 完成复杂统计、批量处理和特殊数据库操作。

#### Q43. Engine、Connection 和 Session 有什么区别？

Engine 是数据库访问入口，负责组织数据库方言、驱动和连接池，通常在应用进程内复用。

Connection 表示一次数据库连接使用过程，负责 SQL 执行和底层事务管理。

Session 是 ORM 层的工作单元，负责对象状态跟踪、事务管理以及数据库连接使用。

通常采用应用级 Engine、请求级 Session 的设计。

#### Q44. add、flush、commit、refresh 和 rollback 有什么区别？

| 操作 | 核心作用 |
|--------|--------|
| add | 将对象加入 Session |
| flush | 生成并执行待处理 SQL |
| commit | 正式提交事务 |
| refresh | 重新查询并加载对象数据 |
| rollback | 回滚事务 |
| close | 结束当前 Session 使用并释放资源 |

flush 后可以获得数据库生成的主键等信息，但数据修改仍然属于当前事务。

commit 会先执行必要的 flush，再提交事务。

#### Q45. 什么是 Identity Map 和 Unit of Work？

Identity Map 维护实体主键与 ORM 对象之间的映射，使同一个 Session 中同一数据库实体通常对应同一个受管理对象。

Unit of Work 跟踪对象的新增、修改和删除，并在 flush 时统一组织相关 SQL。

两者共同实现 ORM 的对象生命周期管理和自动持久化机制。

Identity Map 主要管理对象身份，并不等同于跨请求查询缓存。

#### Q46. 为什么 Session 不能被多个线程或协程同时共享？

Session 是具有内部可变状态的事务管理对象，其中包含当前事务、数据库连接、对象映射和待提交修改。

多个并发执行单元同时使用同一个 Session，可能导致事务及对象状态冲突。

通常同步应用为每个并发线程建立独立 Session，异步应用为每个并发任务建立独立 AsyncSession。

如果多个操作需要共同提交，则应该在同一工作单元中顺序执行。

#### Q47. FastAPI 如何集成异步 PostgreSQL？

通常在应用进程中创建统一的 AsyncEngine 和 AsyncSession 工厂，使用 asyncpg 或 psycopg 异步驱动访问数据库。

通过 FastAPI 的 Depends 与 yield 依赖为请求提供独立 Session。

Service 层明确管理事务边界，请求结束后关闭 Session 并释放连接。

对于 Agent 流式输出与后台任务，需要建立独立、明确的 Session 生命周期，避免长时间占用数据库事务。

#### Q48. 什么是连接池？连接池耗尽如何解决？

连接池通过复用数据库连接，减少重复建立连接、认证和初始化资源的开销。

当连接池耗尽时，应优先检查 Session 泄漏、慢 SQL、长事务、锁等待和过高的请求并发。

解决瓶颈后，再根据数据库容量调整 pool_size、max_overflow 等参数。

对于多个应用实例，还需要计算各进程连接池的总容量，必要时使用 PgBouncer 等独立连接池代理。

#### Q49. 什么是 N+1 查询？如何解决？

N+1 查询是指先执行一次查询获取 N 条主体记录，再分别查询每条记录的关联对象，导致产生 N 次额外查询。

通常由 ORM 懒加载引起，会增加数据库访问次数和网络往返开销。

可以通过 selectinload 使用 IN 批量加载关联对象，也可以通过 joinedload 使用 JOIN 预加载关联数据。

一对多集合通常优先考虑 selectinload，多对一关系可以根据数据规模考虑 joinedload。

#### Q50. 什么是 Alembic？如何进行数据库迁移？

Alembic 是 SQLAlchemy 生态中的数据库迁移工具，通过版本化迁移脚本管理表结构、约束和索引的变化。

通常先修改 ORM Model，再生成并检查迁移脚本，最后执行：

```bash
alembic upgrade head
```

对于大型生产表，可以采用 Expand and Contract，将新增字段、兼容部署、数据回填和旧结构清理拆分为多个阶段，减少迁移对在线业务的影响。

#### Q51. Repository 和 Service 如何分工？如何保证事务正确性？

Repository 负责数据查询和持久化操作，Service 负责业务规则、流程编排和事务边界。

一个业务操作可能涉及多个 Repository，因此通常由 Service 使用同一个 Session 统一管理事务。

Repository 如果独立提交，可能使整个业务流程失去统一回滚能力。

发生数据库异常后，需要根据异常类型回滚事务，并决定是否重试；对外部输入则通过参数化查询、字段白名单和权限校验防止 SQL 注入。

### 模块六：AI Agent 与综合系统设计

这一模块主要训练如何将基础数据库知识转换为项目面试中的工程表达能力。

#### Q52. 为什么 AgentHub 选择 PostgreSQL？

可以从数据模型、事务能力和扩展能力三个方面回答。

数据模型方面，Agent 平台既包含用户、权限、任务和评测结果等结构化数据，也包含工具参数、模型配置和执行轨迹等动态数据，PostgreSQL 可以通过关系型字段与 JSONB 统一管理。

事务方面，PostgreSQL 支持唯一约束、原子更新、MVCC 和行锁，能够保障任务状态和执行记录的正确性。

扩展方面，GIN、全文检索、RLS 和 pgvector 等功能可以进一步支持知识检索、数据隔离和复杂查询。

#### Q53. PostgreSQL、Redis 和向量数据库如何分工？

PostgreSQL 负责核心业务数据和权威状态，例如用户权限、任务记录、执行证据和评测结果。

Redis 负责高频缓存、临时状态、实时进度、接口限流和分布式协调。

向量数据库负责 Embedding 存储、语义检索以及向量相似度搜索。

通过明确不同组件的职责与权威数据来源，可以兼顾访问性能、业务一致性和检索效果。

#### Q54. 如何保证 Agent 工具调用和接口幂等性？

首先为每次逻辑工具调用生成稳定的幂等标识，绑定租户身份和请求参数。

其次通过数据库唯一约束与 ON CONFLICT 实现原子登记，并保存执行状态。

执行过程中可以结合原子任务领取、执行租约和 Fencing Token 管理执行资格。

执行完成后持久化真实结果和证据。对于网络超时等结果未知的情况，通过外部业务状态查询或下游幂等接口进行安全恢复。

#### Q55. 什么是 Outbox 和 Inbox？如何保证消息可靠性？

Outbox 通过在同一个数据库事务中保存业务数据与待发送事件，解决数据库和消息队列之间的双写问题。

Inbox 通过记录已处理的事件 ID，配合业务事务避免重复消息产生额外业务效果。

发布器负责可靠投递，消费者在结果提交后进行 ACK。

由于消息可能重复投递，还需要结合幂等性、重试和对账机制，形成完整的可靠消息处理体系。

#### Q56. 如何设计能够故障恢复的 Agent 任务系统？

首先通过 PostgreSQL 持久化任务状态、幂等键和执行配置。

随后通过 Outbox 和消息队列进行可靠调度，Worker 使用原子更新或 SKIP LOCKED 获取任务。

执行期间通过 Lease 和 Fencing Token 管理执行资格，使用 Redis 保存可重建的实时进度。

最终在短事务中校验执行资格、保存结果与执行证据并更新任务状态，然后确认消息。

发生故障后根据已有任务状态、租约和执行记录继续恢复。

#### Q57. pgvector、Qdrant 和 Milvus 如何选型？HNSW 和 IVFFlat 有什么区别？

pgvector 适合向量数据与关系型业务数据需要紧密结合的场景，可以通过 SQL 和事务统一管理。

Qdrant 适合独立的向量检索服务，支持元数据过滤、稠密和稀疏检索。

Milvus 适合需要独立扩展检索与存储资源的分布式向量检索场景。

索引方面，HNSW 基于多层近邻图，通常具有较好的召回率和查询性能；IVFFlat 基于向量聚类，通常具有较低的索引构建和内存开销。

最终需要通过召回率、延迟、吞吐量和资源成本进行选型。

#### Q58. 如何保证 RAG 知识库更新后的数据一致性？

首先通过 PostgreSQL 管理文档版本、Embedding 模型版本和索引状态。

其次通过可靠的异步任务完成文档解析、切分和向量构建，使用确定性 Chunk ID 与幂等 Upsert 支持任务重试。

新索引完成核验后，通过原子更新发布当前可用版本。

检索请求、缓存和引用证据绑定对应版本，并通过后台对账修复缺失或不一致的数据。

对于删除和权限变更，则由权威权限系统控制数据是否可以参与检索。

#### Q59. 如何设计 Agent 的记忆、检查点和评测数据？

记忆主要服务于模型上下文，可以通过 PostgreSQL 保存完整历史，通过 Redis 加速近期访问，并使用向量数据库实现语义检索。

检查点主要服务于程序执行恢复，需要保存当前节点、运行状态和检查点版本。

评测数据则需要分离执行事实、原始证据、核验结果和派生评分，并绑定模型、数据集及评分器版本。

通过分层建模，可以同时支持上下文构建、断点恢复、历史审计和重新评分。

#### Q60. 如何设计多租户数据隔离？什么是 RLS？

多租户数据库通常采用共享表、独立 Schema 或独立数据库架构。

共享表模式通过 tenant_id 标识数据归属，并通过联合唯一约束和联合外键保证关联完整性。

PostgreSQL RLS 可以在数据库层根据访问策略限制应用角色能够访问和修改的记录。

完整隔离体系还需要服务端身份认证、可信租户绑定、Redis Key 隔离、向量数据库元数据过滤以及文件访问控制。

### 第三部分：PostgreSQL 与 MySQL 核心区别总表

对于就业而言，没有必要分别背诵两套数据库知识。应该先掌握关系型数据库共同原理，再重点区分两者的实现方式。

#### 一、数据库底层实现

| 对比维度 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 默认数据页大小 | 8KB | 16KB |
| 数据组织方式 | Heap Table 堆表 | 聚簇索引 |
| 主键索引叶子节点 | 索引键与 TID | 完整数据行 |
| 普通索引叶子节点 | 索引键与 TID | 索引键与主键 |
| 完整记录读取 | 访问堆表 | 必要时回表 |
| 覆盖查询 | Index Only Scan | Using index |
| 数据缓冲区 | Shared Buffers | Buffer Pool |
| 常规连接模型 | 每连接一个后端进程 | 通常采用线程模型 |
| 默认索引 | B-tree | B+ 树类结构 |

#### 二、事务与并发控制

| 对比维度 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 默认隔离级别 | Read Committed | Repeatable Read |
| MVCC 历史版本 | 堆表元组 | Undo Log |
| 事务标识 | xmin、xmax | DB_TRX_ID |
| 历史版本定位 | 元组版本 | DB_ROLL_PTR |
| 可见性判断 | Snapshot | Read View |
| 历史版本清理 | VACUUM | Purge |
| 普通 RR 查询幻读 | 通过快照避免 | 通过快照避免 |
| 锁定范围保护 | 行锁及其他协调机制 | Gap Lock、Next-Key Lock |
| Serializable | SSI | 更严格的锁机制 |
| 业务自定义锁 | Advisory Lock | GET_LOCK 等 |
| 并发任务领取 | SKIP LOCKED | 现代版本也支持 |

#### 三、日志与持久化

| 对比维度 | PostgreSQL | MySQL InnoDB |
|--------|--------|--------|
| 崩溃恢复日志 | WAL | Redo Log |
| 回滚与历史版本 | MVCC、事务状态 | Undo Log |
| 数据变更复制 | WAL | Binlog |
| CDC | WAL 逻辑解码 | Binlog |
| 日志一致性协调 | PostgreSQL 事务与 WAL 体系 | Redo 与 Binlog 两阶段提交 |
| 检查点 | Checkpoint | Checkpoint |
| 逻辑备份 | pg_dump | mysqldump |
| 时间点恢复 | 基础备份 + WAL | 基础备份 + Binlog |

#### 四、SQL 与开发特性

| 功能 | PostgreSQL | MySQL |
|--------|--------|--------|
| 自增主键 | IDENTITY、SERIAL | AUTO_INCREMENT |
| UPSERT | ON CONFLICT | ON DUPLICATE KEY UPDATE |
| 修改结果返回 | RETURNING | 通常需要其他方式获取 |
| 半结构化数据 | JSONB | JSON |
| JSON 索引 | GIN、表达式索引 | 函数索引、生成列等 |
| 部分索引 | 原生支持 | 无直接对应机制 |
| 条件聚合 | FILTER | CASE WHEN |
| 物化视图 | 原生支持 | 通常自行实现 |
| 行级安全 | RLS | 通常通过权限与业务层实现 |
| 向量检索扩展 | pgvector | 根据版本与产品能力选择 |
| Schema | 数据库内的命名空间 | 基本等同 Database |
| 常见 Python 驱动 | psycopg、asyncpg | PyMySQL、asyncmy |

**最值得掌握的五大区别：数据组织方式、MVCC 实现、默认隔离级别、日志机制以及 PostgreSQL 的 JSONB 与扩展能力。**

其他差异作为面试追问补充即可。

### 第四部分：SQL 高频手写题

数据库笔试和后端面试不仅会考察概念，也经常要求现场编写 SQL。

针对你的就业方向，以下 12 类题型值得实际练习。

统一使用以下简化数据表：

```mermaid
flowchart TD
    n1["agents"]
    n2["id"]
    n1 --> n2
    n3["name"]
    n1 --> n3
    n4["tenant_id"]
    n1 --> n4
    n5["agent_runs"]
    n6["id"]
    n5 --> n6
    n7["agent_id"]
    n5 --> n7
    n8["tenant_id"]
    n5 --> n8
    n9["status"]
    n5 --> n9
    n10["token_usage"]
    n5 --> n10
    n11["duration_ms"]
    n5 --> n11
    n12["created_at"]
    n5 --> n12
    n13["evaluation_results"]
    n14["id"]
    n13 --> n14
    n15["agent_id"]
    n13 --> n15
    n16["model_name"]
    n13 --> n16
    n17["score"]
    n13 --> n17
    n18["latency_ms"]
    n13 --> n18
    n19["created_at"]
    n13 --> n19
```

以下 SQL 以 PostgreSQL 语法为主。

#### 题型一：分组统计

查询每个 Agent 的运行次数和平均 Token 消耗。

```sql
SELECT
    agent_id,
    COUNT(*) AS run_count,
    AVG(token_usage) AS avg_tokens
FROM agent_runs
GROUP BY agent_id;
```

考点：GROUP BY、聚合函数。

#### 题型二：分组之后过滤

查询运行次数超过 100 次的 Agent。

```sql
SELECT
    agent_id,
    COUNT(*) AS run_count
FROM agent_runs
GROUP BY agent_id
HAVING COUNT(*) > 100;
```

考点：WHERE 与 HAVING 的区别。

#### 题型三：包含没有关联记录的数据

查询所有 Agent 的运行次数，包括从未运行过的 Agent。

```sql
SELECT
    a.id,
    a.name,
    COUNT(r.id) AS run_count
FROM agents a
LEFT JOIN agent_runs r
    ON a.id = r.agent_id
GROUP BY a.id, a.name;
```

考点：LEFT JOIN、COUNT(column) 与 NULL。

#### 题型四：查询没有关联记录的数据

查询从未运行过的 Agent。

```sql
SELECT *
FROM agents a
WHERE NOT EXISTS (
    SELECT 1
    FROM agent_runs r
    WHERE r.agent_id = a.id
);
```

考点：NOT EXISTS、反连接。

#### 题型五：查询第二高的分数

查询第二高的不同评测分数，没有第二高分时返回 NULL。

```sql
SELECT MAX(score) AS second_highest
FROM evaluation_results
WHERE score < (
    SELECT MAX(score)
    FROM evaluation_results
);
```

考点：子查询、聚合函数。

这是非常经典的 SQL 面试题。

#### 题型六：分组 TopK

查询每个 Agent 最近三次运行记录。

```sql
WITH ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY agent_id
            ORDER BY created_at DESC, id DESC
        ) AS rn
    FROM agent_runs
)

SELECT *
FROM ranked
WHERE rn <= 3;
```

考点：CTE、窗口函数、分组排名。

这是整个 SQL 手写题中最值得熟练掌握的一类。

#### 题型七：排行榜与并列排名

按照模型平均得分进行排名。

```sql
WITH model_stats AS (
    SELECT
        model_name,
        AVG(score) AS avg_score
    FROM evaluation_results
    GROUP BY model_name
)

SELECT *,
    DENSE_RANK() OVER (
        ORDER BY avg_score DESC NULLS LAST
    ) AS ranking
FROM model_stats;
```

考点：聚合之后进行窗口计算。

#### 题型八：计算任务成功率

```sql
SELECT
    agent_id,
    COUNT(*) AS total,

    ROUND(
        100.0 *
        COUNT(*) FILTER (
            WHERE status = 'succeeded'
        ) / COUNT(*),
        2
    ) AS success_rate

FROM agent_runs
GROUP BY agent_id;
```

这里采用全部运行记录作为分母。如果业务定义要求只统计已经结束的任务，应先过滤相应状态。

MySQL 通用写法：

```sql
SUM(
    CASE WHEN status = 'succeeded'
         THEN 1 ELSE 0
    END
) * 100.0 / COUNT(*)
```

考点：条件聚合、指标统计口径。

#### 题型九：累计值与移动平均

计算每个 Agent 的累计 Token 消耗。

```sql
SELECT
    agent_id,
    token_usage,
    created_at,

    SUM(token_usage) OVER (
        PARTITION BY agent_id
        ORDER BY created_at, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND CURRENT ROW
    ) AS total_tokens

FROM agent_runs;
```

考点：窗口函数、Window Frame。

#### 题型十：游标分页

根据上一页最后一条记录查询下一页。

```sql
SELECT *
FROM agent_runs
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:last_time, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

对应索引：

```sql
CREATE INDEX idx_runs_pagination
ON agent_runs(
    tenant_id,
    created_at DESC,
    id DESC
);
```

考点：联合索引、深分页优化、行值比较。

#### 题型十一：原子条件更新

多个 Worker 同时尝试领取同一个任务。

```sql
UPDATE agent_runs
SET status = 'running'
WHERE id = :run_id
  AND status = 'pending'
RETURNING id;
```

只有成功完成状态转换的事务才能获得本次执行资格。

考点：原子操作、行锁、状态机。

#### 题型十二：数据库幂等登记

假设 `task_requests` 存在联合唯一约束：

```sql
UNIQUE (tenant_id, idempotency_key)
```

创建任务：

```sql
INSERT INTO task_requests (
    tenant_id,
    idempotency_key,
    status
)
VALUES (
    :tenant_id,
    :request_key,
    'pending'
)
ON CONFLICT (tenant_id, idempotency_key)
DO NOTHING
RETURNING id;
```

考点：唯一约束、并发插入、UPSERT、接口幂等。

#### SQL 手写题学习优先级

| 题型 | 重要程度 |
|--------|--------|
| GROUP BY 与 HAVING | ★★★★★ |
| INNER JOIN 与 LEFT JOIN | ★★★★★ |
| 子查询与 NOT EXISTS | ★★★★★ |
| 分组 TopK | ★★★★★ |
| 排名函数 | ★★★★★ |
| 原子条件更新 | ★★★★★ |
| UPSERT 与幂等登记 | ★★★★★ |
| 条件聚合 | ★★★★☆ |
| 第二高分 | ★★★★☆ |
| 游标分页 | ★★★★☆ |
| 累计值与移动平均 | ★★★★☆ |

对于 SQL 手写题，建议至少能够不看答案独立编写 GROUP BY、JOIN、分组 TopK、条件更新和 UPSERT。

### 第五部分：最终复习与就业准备

#### 一、时间有限时，优先复习这 25 道题

这不是企业真实面试频率的统计排名，而是结合你的 Agent 与 Python 后端就业方向给出的复习优先级。

| 顺序 | 题号 | 核心问题 |
|--------|--------|--------|
| 1 | Q01 | PostgreSQL 与 MySQL 的区别 |
| 2 | Q10 | 为什么使用 B+ 树 |
| 3 | Q12 | 聚簇索引与非聚簇索引 |
| 4 | Q13 | 回表、覆盖索引、索引下推 |
| 5 | Q14 | 联合索引与最左前缀 |
| 6 | Q16 | 索引失效 |
| 7 | Q20 | 慢 SQL 与深分页 |
| 8 | Q21 | 事务与 ACID |
| 9 | Q22 | 四种常见并发异常 |
| 10 | Q23 | 事务隔离级别 |
| 11 | Q24 | MVCC 原理 |
| 12 | Q25 | PostgreSQL 与 MySQL MVCC |
| 13 | Q28 | 行锁、间隙锁、Next-Key Lock |
| 14 | Q29 | 幻读与 MVCC |
| 15 | Q30 | 乐观锁与悲观锁 |
| 16 | Q31 | 死锁与长事务 |
| 17 | Q35 | WAL 与 Checkpoint |
| 18 | Q36 | Redo、Undo、Binlog |
| 19 | Q38 | VACUUM 与 Autovacuum |
| 20 | Q43 | Engine、Connection、Session |
| 21 | Q44 | flush 与 commit |
| 22 | Q48 | 数据库连接池 |
| 23 | Q49 | N+1 查询 |
| 24 | Q54 | Agent 幂等性 |
| 25 | Q55 | Outbox 与可靠消息 |

#### 二、最容易混淆的数据库概念

| 概念 A | 概念 B | 核心区别 |
|--------|--------|--------|
| 主键 | 唯一键 | 记录标识与业务唯一性 |
| 外键 | relationship | 数据库约束与 ORM 对象关系 |
| 范式 | 反范式 | 减少冗余与有目的地增加冗余 |
| JSON | JSONB | 原始文本与二进制化结构 |
| WHERE | HAVING | 分组前与分组后过滤 |
| GROUP BY | 窗口函数 | 聚合记录与保留明细 |
| JOIN | UNION | 横向关联与纵向合并 |
| B 树 | B+ 树 | 数据位置与叶子节点组织 |
| 覆盖索引 | 索引下推 | 消除回表与减少回表 |
| 联合索引 | 索引合并 | 多列统一组织与多个索引组合 |
| EXPLAIN | EXPLAIN ANALYZE | 预计执行计划与实际执行分析 |
| 原子性 | 隔离性 | 整体提交与并发控制 |
| 不可重复读 | 幻读 | 单条记录变化与查询集合变化 |
| MVCC | 锁 | 版本可见性与冲突协调 |
| RC | RR | 语句级快照与事务级快照 |
| 乐观锁 | 悲观锁 | 检测冲突与提前锁定 |
| Gap Lock | Next-Key Lock | 间隙与间隙加记录 |
| 锁等待 | 死锁 | 普通等待与循环等待 |
| WAL | Checkpoint | 日志恢复与恢复起点管理 |
| Redo Log | Undo Log | 重做修改与撤销修改 |
| VACUUM | ANALYZE | 版本清理与统计信息 |
| Session | Connection | ORM 工作单元与连接使用 |
| flush | commit | 事务内数据同步与正式提交 |
| default | server_default | 应用默认值与数据库默认值 |
| create_all | Alembic | 初始化与结构演进 |
| 参数化查询 | 预编译 | SQL 安全绑定与处理结果复用 |
| Outbox | CDC | 可靠事件设计与数据变化捕获 |
| 幂等性 | 分布式锁 | 业务效果与资源互斥 |
| Lease | Fencing Token | 执行资格期限与执行版本控制 |

#### 三、将 PostgreSQL 和 Redis 知识串联起来

现在已经完成了两门数据库课程，可以进一步理解很多后端技术实际上在解决相似的问题。

| 业务问题 | PostgreSQL 方案 | Redis 方案 |
|--------|--------|--------|
| 原子计数 | UPDATE value = value + 1 | INCR |
| 条件更新 | UPDATE WHERE | Lua |
| 防止重复创建 | UNIQUE + ON CONFLICT | SET NX |
| 并发冲突检测 | Version / CAS | WATCH |
| 资源互斥 | 行锁、咨询锁 | 分布式锁 |
| 任务领取 | SKIP LOCKED | Stream 消费者组 |
| 延迟任务 | 时间字段与索引 | ZSet |
| 状态存储 | 业务状态表 | Hash |
| 排行榜 | 窗口函数、统计表 | ZSet |
| 历史记录 | 关系型表 | List / Stream |
| 数据过期 | 定时清理、分区管理 | TTL |
| 故障恢复 | WAL、备份 | RDB、AOF |
| 数据复制 | WAL 流复制 | 主从复制 |

从系统设计角度，两者的主要区别在于：

**PostgreSQL 擅长保障复杂业务数据的正确性和持久化，Redis 擅长高速共享数据访问与运行时协调。**

#### 四、建议完成的数据库实践实验

为了避免学完之后只会回答八股，可以在自己的项目或独立测试环境中完成六个小实验。

| 实验 | 实践内容 | 验收指标 |
|--------|--------|--------|
| SQL 综合查询 | JOIN、CTE、窗口函数 | 查询结果正确 |
| 索引优化 | 单列、联合、覆盖索引 | 延迟、页面访问量 |
| MVCC 验证 | 两个数据库会话验证 RC、RR | 快照与读取结果 |
| 并发任务领取 | 普通更新与 SKIP LOCKED | 重复领取、吞吐量 |
| ORM 性能优化 | Lazy Loading 与 selectinload | SQL 次数、延迟 |
| 故障恢复 | Outbox、重复消息、Worker 宕机 | 任务恢复与重复执行情况 |

其中 **索引优化、并发任务领取、ORM 性能优化** 最值得实际完成，因为这三类实验能够直接形成可量化的项目优化成果。

#### 五、数据库最终知识体系

```mermaid
flowchart TD
    n1["关系型数据库"]
    n2["01 如何操作数据？"]
    n1 --> n2
    n3["CRUD"]
    n2 --> n3
    n4["JOIN / GROUP BY"]
    n2 --> n4
    n5["子查询 / CTE"]
    n2 --> n5
    n6["窗口函数"]
    n2 --> n6
    n7["UPSERT / RETURNING"]
    n2 --> n7
    n8["02 如何组织数据？"]
    n1 --> n8
    n9["主键 / 外键 / 约束"]
    n8 --> n9
    n10["三大范式"]
    n8 --> n10
    n11["实体关系"]
    n8 --> n11
    n12["JSONB"]
    n8 --> n12
    n13["状态机 / 多租户"]
    n8 --> n13
    n14["03 如何提高查询性能？"]
    n1 --> n14
    n15["B+树"]
    n14 --> n15
    n16["聚簇索引 / 回表"]
    n14 --> n16
    n17["联合索引 / 覆盖索引"]
    n14 --> n17
    n18["GIN / 部分索引"]
    n14 --> n18
    n19["执行计划"]
    n14 --> n19
    n20["慢SQL / 分页"]
    n14 --> n20
    n21["04 如何保证并发正确性？"]
    n1 --> n21
    n22["ACID"]
    n21 --> n22
    n23["隔离级别"]
    n21 --> n23
    n24["MVCC"]
    n21 --> n24
    n25["行锁 / 间隙锁"]
    n21 --> n25
    n26["乐观锁 / 悲观锁"]
    n21 --> n26
    n27["死锁 / 原子操作"]
    n21 --> n27
    n28["05 如何保证数据可靠性？"]
    n1 --> n28
    n29["WAL / Checkpoint"]
    n28 --> n29
    n30["Redo / Undo / Binlog"]
    n28 --> n30
    n31["VACUUM"]
    n28 --> n31
    n32["主从复制"]
    n28 --> n32
    n33["备份 / PITR"]
    n28 --> n33
    n34["06 Python如何访问数据库？"]
    n1 --> n34
    n35["SQLAlchemy"]
    n34 --> n35
    n36["Engine / Session"]
    n34 --> n36
    n37["事务管理"]
    n34 --> n37
    n38["FastAPI / AsyncSession"]
    n34 --> n38
    n39["连接池"]
    n34 --> n39
    n40["Alembic"]
    n34 --> n40
    n41["N+1查询"]
    n34 --> n41
    n42["07 如何设计AI Agent系统？"]
    n1 --> n42
    n43["PostgreSQL + Redis + 向量库"]
    n42 --> n43
    n44["pgvector"]
    n42 --> n44
    n45["RAG数据一致性"]
    n42 --> n45
    n46["分层记忆与Checkpoint"]
    n42 --> n46
    n47["评测与执行证据"]
    n42 --> n47
    n48["Outbox / Inbox"]
    n42 --> n48
    n49["幂等与执行租约"]
    n42 --> n49
    n50["RLS与多租户"]
    n42 --> n50
```

### 第六部分：接下来应该学习什么？

结合之前已经学习的 Python、FastAPI、计算机网络、机器学习基础、Redis、PostgreSQL，以及你的 AgentHub 和 Interview-Forge 项目经历，接下来建议按照以下顺序推进。

| 顺序 | 学习模块 | 重点内容 |
|--------|--------|--------|
| 1 | 操作系统 | 进程、线程、调度、内存、虚拟内存、IPC |
| 2 | Python 并发编程 | GIL、asyncio、线程池、进程池、并发控制 |
| 3 | 消息队列 | Kafka、RabbitMQ、Celery、可靠消息 |
| 4 | Docker 与 Linux 工程 | 容器、Namespace、Cgroups、部署、沙箱 |
| 5 | 深度学习 | 神经网络、反向传播、损失函数、优化器 |
| 6 | Transformer 与 LLM | Attention、KV Cache、训练、推理、微调 |
| 7 | Agent 专项复习 | RAG、MCP、工具调用、上下文工程、评测 |
| 8 | 综合系统设计 | 高并发、高可用、分布式一致性 |

**下一门课程最推荐学习操作系统，并将 Python 并发编程结合进去。**

因为前面学习 Redis 和 PostgreSQL 时，已经多次涉及进程、线程、I/O 多路复用、写时复制、内存页、锁、死锁、异步任务和连接池。

操作系统能够解释这些技术背后的共同原理，也与你的 Interview-Forge 沙箱判题项目直接相关，包括 Bubblewrap、Namespace、Cgroups、进程隔离和资源限制。

至此，PostgreSQL 与 MySQL 课程正式结束，包括七个教学阶段、知识查漏补缺、60 道核心面试题以及 12 类 SQL 手写题。当前阶段已经具备较完整的关系型数据库知识框架，后续以实践和面试复习为主即可，不需要继续深入数据库源码和 DBA 专项知识。
