from __future__ import annotations


# ============================================================================
# 文件角色：书架目录登记表 —— 整个学习站唯一的“人工维护层”。
# 三层架构中本文件的位置：
#   ① 本文件（library_catalog.py）  人工维护：决定哪些课程能上架、叫什么、
#                                   归哪类、源文件在哪、课程简介怎么写。
#   ② 自动生成层（build_library.py）读取本登记表，按 source 读 Markdown，
#                                   经 split_chapters() 拆章并渲染成 library/ 下的
#                                   模块页/章节页/manifest.json/search-index.json；
#                                   hot100 模块则由 build_hot100.py 单独生成。
#   ③ 校验与运行时（check_hot100.py / study_server.py）
#                                   check_hot100.py 断言生成结果与本表一致
#                                   （模块数 = 本表条数 + 1、mermaid 图数量核对、
#                                   路由与清单完整性）；study_server.py 用
#                                   manifest.json 校验 module/content id，把
#                                   浏览/完成事件写入 content_events，驱动进度与复习。
# 一句话：生成器和校验器都是机器，“要不要上线、长什么样、简介怎么写”只有这张表说了算。
# 研究阅读建议：先读本表 → 再看 build_library.build() 消费本表的位置 → 最后对照
# check_hot100.py 与 study_server.py 看校验与学习记录链路，三处共同定义“登记”的全部含义。
# 内容权利边界：本表是人工登记的发布白名单，不是抓取/自动发现入口。新增来源前，
# 必须确认是自有内容、明确许可/授权或可合法再分发的公有领域内容，并记录来源与许可；
# 对权利状态不明的第三方书籍，不新增、不扩充章节/图片、不把批量抓取目录接入构建。
# 已有历史来源目前仅维持既有登记，不代表权利已确认；移除或重写其历史需单独评估。
# ============================================================================


# 只登记适合连续阅读的权威 Markdown 源。临时稿、demo README、二进制副本
# 和包含凭据的文本文件不会被自动扫描或发布。
# `about` 是面向学习者的模块简介（人工维护），生成器优先使用它；
# 未登记时才回退到从源笔记开头自动提取。

# ----------------------------------------------------------------------------
# 每条记录（一个 dict）登记一个课程模块，字段约定如下（均为必填，除非注明可选）：
#   id        稳定英文标识，全表唯一。它决定模块目录名 library/<id>/、
#             manifest 里的 module_id、以及每章学习记录键 content_id=<id>:NN；
#             study_server 的 valid_content() 与 content_events 都按它记账，
#             发布后不应改动（会切断既有学习记录与旧路由的对应关系）。
#   title     书架卡片与页头的课程标题（人工整理，优先于源文件标题；
#             源标题只作兜底，见 build_library.build() 的 `title or book_title`）。
#   category  书架分类（首页筛选按钮按它分组）；新模块建议沿用既有分类名。
#   source    源 Markdown 相对于“笔记根目录”(NOTES_ROOT) 的相对路径。
#             生成器按它读文件，再经 split_chapters() 以 `## ` 二级标题拆章，
#             同时用于站内本地链接重写与 mermaid 图数量核对；
#             路径无效会直接导致构建失败。
#   about     人工维护的课程简介。生成器取 `definition.get("about") or
#             module_about(...)`：登记了就用人工版，未登记才自动从源笔记开头抽取。
#             新模块建议第一时间写好 about，否则页面简介是不可控的自动摘要
#             （曾有“视频简介 / 整理自原笔记”等元信息被自动摘要泄漏，
#             见 docs/项目全面审查报告-2026-09-19.md 的处置记录）。
#   unit      （可选）章节计量单位，默认 "章"；仅 hot100 登记为 "题"。
# ----------------------------------------------------------------------------
# 新增模块的标准流程与校验点：
#   1. 在 LIBRARY_MODULES 末尾追加一条记录：先定 id/title/category，再核对 source
#      真实指向一份可连续阅读的 Markdown（临时稿、demo README、含凭据文件一律不登记）。
#   2. 运行 python build_library.py 重建 library/（生成模块页与 manifest）。
#   3. 运行 python check_hot100.py 校验：它断言
#          len(library_modules) == len(LIBRARY_MODULES) + 1   （+1 是 hot100 模块），
#      并对每条登记的 source 统计 ```mermaid 数量、与生成章节页逐条核对；
#      新增模块后该等式与 mermaid 数量必须仍成立，否则校验失败。
#   4. 运行时链路：study_server.py 的 record_content_view() / complete_content()
#      先经 valid_content() 对照 manifest（即本表的产物）校验 module_id/content_id，
#      才会把 view/complete 事件与 round_no 写进 content_events；
#      因此本表就是“哪些内容能记学习进度”的唯一开关。
# ----------------------------------------------------------------------------
LIBRARY_MODULES = [
    {"id": "java-core", "title": "Java 核心：语言根基", "category": "Java 语言", "source": "Java校招/01-Java核心.md",
     "about": "从 JDK/JVM 与字节码讲起，覆盖类型系统、面向对象、枚举、String 与集合源码（ArrayList/HashMap 精读）、泛型擦除、反射与动态代理、异常、IO/NIO、序列化，再到 Java 8/17/21 新特性，最后以 52 道自测题收尾。建议按章节顺序通读，每章先答“面试追问”再对答案；本课不含并发原语、JMM、类加载与 GC，这些由后续课程展开。"},
    {"id": "java-concurrency", "title": "Java 并发编程：线程、锁与高并发", "category": "Java 语言", "source": "Java校招/02-Java并发编程.md",
     "about": "从线程状态、JMM 与 happens-before 讲起，深入 volatile、synchronized 锁升级、CAS、AQS、ReentrantLock、并发集合、线程池七参数、ThreadLocal 内存泄漏，再到并发工具、CompletableFuture、死锁排查与 JDK 21 虚拟线程，最后以 53 道自测题收尾；建议先读完《Java 核心》再学本课，每个知识点用“五连问”（解决什么问题、底层实现、怎么用、代价、坑）过一遍。"},
    {"id": "jvm", "title": "JVM：内存区域、垃圾回收与类加载", "category": "Java 语言", "source": "Java校招/03-JVM.md",
     "about": "从运行时数据区与对象生命周期讲起，深入 GC 算法与收集器（Parallel/CMS/G1/ZGC）、类加载与双亲委派，再到 JVM 工具、OOM 排查与调优流程，最后以分主题自测题收尾；建议先读完《Java 核心》与《Java 并发编程》。"},
    {"id": "operating-system", "title": "操作系统：进程线程、内存与 IO 模型", "category": "计算机基础", "source": "Java校招/04-操作系统.md",
     "about": "覆盖操作系统基础、进程线程与调度、IPC、同步与死锁、虚拟内存与页面置换、五种 IO 模型与 select/poll/epoll、零拷贝，以及 Linux 常用排查命令，最后以分主题自测题收尾。"},
    {"id": "computer-network", "title": "计算机网络：TCP/IP、HTTP 与 WebSocket（速览）", "category": "计算机基础", "source": "Java校招/05-计算机网络.md",
     "about": "从 OSI/TCP/IP 分层与 IP 基础讲起的快速概览：TCP 三次握手四次挥手、可靠传输与拥塞控制、HTTP/HTTPS 版本演进、DNS 与 WebSocket，最后以分主题自测题收尾。篇幅精简，适合面试前快速过一遍；需要系统深入请读同分类的《计算机网络：从物理层到工程可靠性（深度精讲）》。"},
    {"id": "computer-network-deep", "title": "计算机网络：从物理层到工程可靠性（深度精讲）", "category": "计算机基础", "source": "计算机网络深度/计算机网络：从物理层到工程可靠性.md",
     "about": "按八个阶段系统梳理网络全栈：网络分层与封装、物理层与数据链路层（以太网/ARP/交换机/VLAN）、网络层（IP/子网/路由/NAT）、传输层 TCP 与 UDP（握手挥手/可靠传输/流量与拥塞控制/TIME_WAIT/工程异常）、应用层（HTTP 演进/HTTPS 与 TLS/DNS/轮询·SSE·WebSocket/CORS）、网络编程与五种 I/O 模型（select/poll/epoll/Reactor/asyncio/FastAPI）、互联网服务架构（正向与反向代理/Nginx/负载均衡/CDN 网关/RPC 与 gRPC/消息队列/Docker 与 K8s 网络/MCP），以及网络安全与工程可靠性（攻击防御/鉴权/超时重试/幂等/限流/熔断降级/可观测/排障）。一轮对话一章，配知识框架图与高频面试题，是速览版的深度补充。"},
    {"id": "mysql", "title": "MySQL：索引、事务、MVCC 与优化", "category": "数据存储", "source": "Java校招/06-MySQL.md",
     "about": "以 InnoDB 为主线，覆盖架构与存储引擎、B+ 树索引与覆盖索引、事务 ACID、隔离级别、MVCC 与 ReadView、行锁与间隙锁、三大日志与两阶段提交、SQL 优化与分库分表，最后以分主题自测题收尾。"},
    {"id": "redis", "title": "Redis：数据结构、缓存与高可用", "category": "数据存储", "source": "Java校招/07-Redis.md",
     "about": "覆盖五种数据结构与底层编码、单线程模型、事务与 Lua、RDB/AOF 持久化、缓存穿透/击穿/雪崩与一致性方案、分布式锁与 Redisson、主从/哨兵/Cluster 高可用，最后以分主题自测题收尾。"},
    {"id": "java-web", "title": "Java Web 基础：Servlet、Tomcat、Maven、Git 与前后端分离", "category": "Web 与框架", "source": "Java校招/08-JavaWeb基础.md",
     "about": "从一次请求的完整链路讲起，覆盖 Cookie/Session、Servlet 生命周期与 Filter、Tomcat 架构与线程模型，再到 Maven 坐标/依赖/生命周期、Git 三区与回滚、RESTful 设计与 JWT/CORS，最后以 34 道自测题收尾；建议先读完《Java 核心》再进入本课，是 Spring 家族的直接前置。"},
    {"id": "spring-family", "title": "Spring 家族：IoC/AOP、Boot 自动装配、MVC 与 MyBatis", "category": "Web 与框架", "source": "Java校招/09-Spring家族.md",
     "about": "从 IoC/DI 与 Bean 生命周期讲起，深入三级缓存解决循环依赖、AOP 动态代理、Spring Boot 自动装配原理，再到 Spring MVC 请求流程、统一异常处理、MyBatis 缓存与 MyBatis-Plus 增强，最后以 36 道自测题收尾；建议先读完《Java Web 基础》。"},
    {"id": "design-patterns", "title": "设计模式：23 种模式与框架源码体现", "category": "Web 与框架", "source": "Java校招/10-设计模式.md",
     "about": "先讲七大设计原则，再按创建型（单例/工厂/建造者/原型）、结构型（代理/适配器/装饰器/组合/外观）、行为型（模板/策略/观察者/责任链/迭代器）逐类展开，最后用对照表梳理 Spring/MyBatis/Netty 等框架源码中的体现，以 28 道自测题收尾。"},
    {"id": "message-queue", "title": "消息队列：Kafka/RocketMQ/RabbitMQ 选型、可靠性与高可用", "category": "分布式与工程", "source": "Java校招/11-消息队列.md",
     "about": "从为什么用 MQ 与核心模型讲起，对比 Kafka/RocketMQ/RabbitMQ 选型，深入消息可靠性三段保证、顺序消息、重复消费与幂等、积压排查、高可用副本机制，最后精读 Kafka 存储与消费者组原理，以 30 道自测题收尾。"},
    {"id": "distributed-basics", "title": "分布式基础：CAP、分布式事务、分布式 ID 与幂等", "category": "分布式与工程", "source": "Java校招/12-分布式基础.md",
     "about": "从分布式挑战讲起，覆盖 CAP/BASE、2PC/3PC、TCC/SAGA/Seata 四种模式、分布式 ID（雪花/号段）、接口幂等、一致性哈希与分布式锁对比，最后以 30 道自测题收尾；建议先读完《消息队列》。"},
    {"id": "microservices-highconcurrency", "title": "微服务与高并发：Spring Cloud、限流熔断与秒杀设计", "category": "分布式与工程", "source": "Java校招/13-微服务与高并发.md",
     "about": "从微服务拆分原则讲起，覆盖 Nacos 注册配置中心、Gateway 网关、OpenFeign 与负载均衡，再到限流四算法、熔断降级与 Sentinel，最后以秒杀系统分层设计收尾并落地缓存一致性，以 32 道自测题收尾；建议先读完《分布式基础》。"},
    {"id": "devops", "title": "部署与运维：Linux、Docker、Kubernetes 与 CI/CD", "category": "分布式与工程", "source": "Java校招/14-部署与运维.md",
     "about": "从 Linux 常用命令与性能排查讲起，覆盖 Docker 镜像/容器/Dockerfile、Kubernetes 核心对象与滚动更新回滚、CI/CD 流水线与发布策略、日志与监控体系，最后以 28 道自测题收尾，完成从代码到线上的闭环。"},
    {"id": "interview-sprint", "title": "校招面试冲刺：八股自测、项目总结与系统设计", "category": "面试方法论", "source": "Java校招/15-校招面试冲刺.md",
     "about": "全部课程收尾课：40 道全科八股自测总表定位薄弱点，STAR 法准备项目与简历，系统设计答题框架与秒杀/短链/IM 三母题，模拟面试高频问答与一周冲刺计划，最后给出完整学习闭环与参考资料。"},
    {"id": "python", "title": "Python 实用入门与 AI 开发", "category": "编程基础与训练", "source": "Python/Python实用入门与AI开发：语法、API、并发及工程实践.md",
     "about": "从语法、容器与类型标注讲到调用大模型 API、FastAPI 服务和并发，最后落到完整 AI 项目结构；想用 Python 做 AI 开发可一路顺读。"},
    {"id": "python-interview", "title": "Python 八股：经典面试题", "category": "编程基础与训练", "source": "Python八股/Python八股经典面试题.md",
     "about": "整理自 GitHub taizilongxu/interview_python（约 17.4k stars，仓库未声明 LICENSE，仅作个人学习记录）的「Python语言特性」30 题：函数参数传递、元类、staticmethod/classmethod、类变量、自省、推导式、下划线约定、字符串格式化、迭代器与生成器、*args/**kwargs、装饰器、鸭子类型、重载、新式类、__new__/__init__、单例、作用域、GIL、协程、闭包、lambda、函数式、拷贝、垃圾回收、List、is、readlines、Py2/3 差异、super、range 等。"},
    {"id": "linux-minimal", "title": "只学够用的 Linux：零基础最小入门教程", "category": "编程基础与训练", "source": "Linux入门/只学够用的Linux.md",
     "about": "面向零基础的 Linux 最小入门教程：内核与发行版、Shell 与命令、目录/文件/路径、复制移动删除、查看编辑、特殊符号、用户权限、apt、ssh、目录结构，以及网络下载、压缩、后台任务、资源查询、挂载、环境变量、Bash 配置和系统排障等常用工具；含 30+ 张 WebP/GIF 演示图（动图保留原格式）。整理自 zouht.com（作者 ChrisKim/颢天），仅个人学习记录。"},
    {"id": "acm-io", "title": "ACM 输入输出专题：Java + Python", "category": "编程基础与训练", "source": "ACM输入输出专题/ACM输入输出专题.md",
     "about": "面向机考和在线判题的基础专题：先讲清 ACM 与 LeetCode 核心代码的区别，再从单组、T 组、EOF、数组、矩阵、含空格整行、超大数据等高频输入模型，分别给出 Java 和 Python 的从浅入深写法、输出格式与常见坑。适合作为刷题前的输入输出热身，也适合考前快速查模板。"},
    {"id": "ai-math-review", "title": "AI 岗数学复习手册：线代与概率速查", "category": "编程基础与训练", "source": "机器学习/AI岗数学复习手册.md",
     "about": "面向已有课程基础、考前快速复习的线代与概率速查手册：10 章串起矩阵运算、特征值/SVD/PCA、矩阵微积分、概率公理与贝叶斯、随机变量与常见分布、参数估计、信息论与损失函数，最后附高频题型和 30 分钟速记。不是从零教材，适合 2–4 小时过一遍。"},
    {"id": "machine-learning", "title": "机器学习快速入门", "category": "编程基础与训练", "source": "机器学习/机器学习快速入门：从基本概念到完整实践.md",
     "about": "从问题定义、样本与标签讲起，走通回归、分类、无监督、模型评估与调参，并以鸢尾花案例收尾，附最小数学基础与工程陷阱附录。"},
    {"id": "deep-learning", "title": "深度学习与 Transformer", "category": "编程基础与训练", "source": "机器学习/深度学习快速入门：从神经网络到 Transformer.md",
     "about": "以 PyTorch 为主线，从神经网络如何学习讲到 CNN、Transformer、迁移学习、生成模型与部署，附学习路线与一页速记。"},
    {"id": "transformer-rag-engineering", "title": "从 Transformer 到 RAG 与 Agent 工程", "category": "大模型应用", "source": "大模型与RAG工程/从Transformer到RAG与Agent工程.md",
     "about": "由 16 轮对话整理而成，一次对话一章。第一部分讲向量数据库（Milvus/Qdrant）、任务编排与 LangGraph、Function Calling 与 MCP、CLI/Skill；第二部分是全书重点，用六个阶段把 Transformer 讲透——诞生背景与前置知识、Attention（QKV/多头/Mask）、完整网络结构（位置编码/FFN/残差/LayerNorm/Encoder-Decoder/Cross-Attention）、训练原理、从 Transformer 到现代大语言模型、与 RAG/Agent/微调/部署的结合；第三部分承接 Transformer，先讲清 Embedding/Reranker/LLM 都建立在 Transformer 之上，再依次讲 BM25、Embedding 训练与 Rerank 精排。重点章节配 Mermaid 流程图与代码生成的 SVG 示意图，每章附面试要点与自测题。"},
    {"id": "lora", "title": "LoRA 微调实践", "category": "编程基础与训练", "source": "单行本/lora微调.md",
     "about": "六步走通大模型微调链路：需求与技术选型、整体流程、模型微调、部署暴露接口，再到 Web 后端调用。"},
    {"id": "rag", "title": "RAG：从检索原理到生产实践", "category": "大模型应用", "source": "单行本/RAG技术完整学习笔记：从检索原理到生产实践.md",
     "about": "从文档接入、分块与 Embedding 讲到检索、重排与答案生成，再进入 Agentic RAG、GraphRAG 以及评测、故障诊断与生产工程。"},
    {"id": "langchain", "title": "LangChain 入门与工程实践", "category": "大模型应用", "source": "langchain/LangChain入门学习笔记.md",
     "about": "从第一次调用模型到消息与 Runnable、工具调用、Agent、RAG 与 LangGraph，覆盖记忆、评估、生产部署和常见误区。"},
    {"id": "agent-development", "title": "Agent 开发：从原理到落地", "category": "大模型应用", "source": "单行本/Agent 开发学习笔记：从原理、技术栈到工程落地.md",
     "about": "从模型调用到 Agent Loop、工具与 MCP，逐步覆盖 Planning、多 Agent、人工介入、安全与可观测性，最后给完整开发流程与示例。"},
    {"id": "mcp", "title": "Function Calling 与 MCP", "category": "大模型应用", "source": "0816MCP/Function Calling 与 MCP 协议：设计原理与工程实践.md",
     "about": "先给结论再讲机制：Function Calling 的局限、MCP 的 Host/Client/Server 与两层协议，并用 Python 实现最小 Server、配置调试与生产安全。"},
    {"id": "agent-cli", "title": "Hermes、OpenClaw、Codex 与 Claude Code", "category": "产品与框架拆解", "source": "20260419_Hermes_Agent/Hermes、OpenClaw、Codex 与 Claude Code：Agent 与 CLI 学习笔记.md",
     "about": "横向比较四类主流 Agent 工具：Agent Loop、指令文件、Skills、Subagents、记忆与安全边界，再到选型与四个典型工作流。"},
    {"id": "deepseek-harness", "title": "DeepSeek Harness 插件化架构", "category": "产品与框架拆解", "source": "20260419_Hermes_Agent/DeepSeek Harness 学习笔记：一切皆插件的 Agent Harness.md",
     "about": "以事实基线逐层验证「一切皆插件」：插件内核、Profile/Bundle/Patch、内置插件地图、省 Token 机制与自进化，并客观列出风险与不足。"},
    {"id": "ai-infra", "title": "AI Infra：训练、推理与 MLOps", "category": "编程基础与训练", "source": "单行本/AI Infra完整学习笔记：从GPU、分布式训练到大模型推理与MLOps.md",
     "about": "从 Linux、GPU 与 CUDA 基础到分布式训练与大模型并行，再到推理服务、K8s 调度与可观测性，含完整项目、面试问题与学习路线。"},
    {"id": "compiler-interview", "title": "AI 编译器岗位面试速记", "category": "岗位与进阶", "source": "单行本/仓颉 AI 编译器岗位面试速记：编译器基础、AI Coding Agent 与工程实践.md",
     "about": "面向仓颉 AI 编译器岗位面试：一条编译流水线、核心概念、AI 编译器与 Codex/Trae 的关系，含高频问答与一周准备路线。"},
    {"id": "agent-backend-interview", "title": "Agent 岗位后端高频题", "category": "后端与算法题", "source": "Agent后端八股/Agent岗位后端高频题.md",
     "about": "整合自 GitHub 开源仓库 Snailclimb/JavaGuide（★159k，Apache-2.0）的问答式题集，共 288 题。Agent 岗位的后端问题通常不单独成轮，而是揉在系统设计里追问——说用了缓存就追问穿透雪崩、说异步就追问消息不丢与幂等、说流式就追问 SSE 与长连接。按 Redis 与缓存、MySQL 与索引、消息队列、网络协议、Java 并发五章组织，每章内保留原文的分类与 ⭐ 重点标记。Java 并发一章为 Java 专属，其余语言无关；原配图改为文字标注以避免离线裂图。"},
    {"id": "agent-quiz-recital", "title": "Agent 面试高频考点手册", "category": "Agent 面试题", "source": "Agent八股背诵/Agent面试高频考点手册.md",
     "about": "整合自 GitHub 开源仓库 WeThinkIn/AIGC-Interview-Book（★5k，持续维护三年，GPL-3.0）的「AI Agent基础」全部 10 篇高频考点，共 343 题。最大特点是**每题标注难度与考察频率**（⭐⭐~⭐⭐⭐⭐⭐），可直接按频率筛选必背题；部分题附「面试金句」（被追问时的标准答法）与「面试追问」（面试官会接着问的方向）。覆盖 Agent 基础与本质、设计模式与工作流编排、记忆与上下文工程、MCP 与 A2A 协议、Agent RAG、编码 Agent 与 AgentOS、Harness Engineering、自进化 Agent、企业级平台落地、安全评测与 AgentOps 十个知识域。"},
    {"id": "agent-real-interviews", "title": "Agent 岗位真实面经（外部整合）", "category": "公司面经", "source": "外部面经参考/01-Agent岗位真实面经.md",
     "about": "整合自 GitHub 开源仓库 Zchary1106/agent-interview-hub（MIT）：字节、阿里、腾讯、美团、百度、快手、小红书、华为、蚂蚁、商汤与 OpenAI、Anthropic、微软、谷歌、初创公司共 15 家，每家含「岗位与招聘方向 → 面试问答题库 → 真实面经实录」三层，附牛客等原始讨论链接。仅按层级重组，问答正文未改；社区整理内容，关键结论请自行核实。"},
    {"id": "ai-agent-coding-interview", "title": "AI 与 Agent 手撕代码题（外部整合）", "category": "项目与手撕", "source": "外部面经参考/02-AI与Agent手撕代码题.md",
     "about": "整合自 GitHub 开源仓库 Zchary1106/agent-interview-hub（MIT）的「面试算法题」：12 道非 LeetCode 题，按由浅入深分四层——模型基础算子（Softmax/交叉熵/Attention/LoRA）、检索与排序、工具与 Agent 运行时（参数校验、循环守卫、幂等、SSE）、可观测与多 Agent 冲突。每题含 Python 参考实现与追问，题目与代码保持原文未改。"},
    {"id": "agent-interview-advanced", "title": "Agent 岗位进阶与纵深面试", "category": "岗位与进阶", "source": "外部面经参考/agent-interview-advanced.md",
     "about": "补齐基础问答之外的高阶内容，整合自 agent-interview-hub（MIT）：2026 工程化新考点（Runtime、Durable Execution、工具规模化）、Harness 与编码代理测评、发布门禁、Agent 安全与评估体系、自进化 Agent、企业级 AgentOS，以及跨公司岗位能力矩阵、高频题证据模型与牛客热帖拷打题。"},
    {"id": "agent-project-practice", "title": "Agent 项目实战与 STAR 表达", "category": "项目与手撕", "source": "外部面经参考/agent-project-practice.md",
     "about": "面试最容易被连续追问 20 分钟的部分：先建立简历四行模板与 STAR 表达框架、10–20 分钟追问链的 0–3 分自评标准，再准备三个可深挖的项目（RAG 知识问答、多 Agent 协作、生产级 Agent 应用，含架构图）与 6 道实操考题。"},
    {"id": "agent-tech-interview", "title": "Agent 技术专题面试题库", "category": "Agent 面试题", "source": "外部面经参考/agent-tech-interview.md",
     "about": "按技术专题组织的问答与深度解析（约 24 万字），每专题独立成章便于按薄弱点跳读：核心概念与设计模式、Context Engineering、Function Calling 与 MCP、框架与编排、Agentic RAG 与 GraphRAG、模型微调（SFT/LoRA/RLHF）、推理优化与部署、八股文综合题库、工程化与系统设计。"},
    {"id": "agent-interview-guide", "title": "Agent 面试路线图与资源索引", "category": "面试方法论", "source": "外部面经参考/agent-interview-guide.md",
     "about": "从宏观建立备考框架：12 周 Agent 工程师进阶路线、最新面经索引、海外顶级 AI 公司面试攻略（2026）、GitHub 热门 Agent 资源整理，以及其他公司（快手、携程等）面经。适合作为整轮复习的起点与收尾清单。"},
    {"id": "ai-basics", "title": "AI 通识与大模型基础", "category": "大模型应用", "source": "langchain/第1章. AI通识与基础/第1章. AI通识与基础 副本.md",
     "about": "从模型、数据与算力三大要素出发，讲解大模型训练与 API 调用规范，覆盖 DeepSeek、百炼等平台、本地部署与开发环境准备。"},
    {"id": "xiaolin-agent", "title": "小林：Agent 面试题", "category": "Agent 面试题", "source": "小林面试笔记AI/agent/《Agent 面试题》.md",
     "about": "大厂 Agent 高频面试题合集：概念与架构、设计范式、任务拆分、记忆机制、反思机制、Multi-Agent 协作与工程实践。"},
    {"id": "xiaolin-rag", "title": "小林：RAG 面试题", "category": "大模型面试题", "source": "小林面试笔记AI/rag/《RAG 面试题》.md",
     "about": "RAG 高频面试题合集：原理与流程、Chunking、Embedding、向量数据库、检索优化、Query 改写、幻觉规避与生产落地。"},
    {"id": "xiaolin-tools", "title": "小林：LLM 工具调用面试题", "category": "大模型面试题", "source": "小林面试笔记AI/tools/《LLM 工具调用面试题》.md",
     "about": "工具调用高频面试题合集：Function Calling、MCP 协议、Agent Skill、A2A、SSE/WebSocket/WebRTC 通信与 LLM 网关。"},
    {"id": "xiaolin-llm", "title": "小林：大模型工程面试题", "category": "大模型面试题", "source": "小林面试笔记AI/llm/《大模型工程面试题》.md",
     "about": "大模型底层工程面试题合集：Transformer、Attention 优化、训练与对齐、LoRA/QLoRA、KV Cache、量化、MoE 与 Prompt 工程。"},
    {"id": "xiaolin-langchain", "title": "小林：LangChain 框架面试题", "category": "大模型面试题", "source": "小林面试笔记AI/langchain/《LangChain 框架面试题》.md",
     "about": "LangChain 高频面试题合集：Chain/Runnable/LCEL、Agent 构建、工具注册、记忆管理、LangGraph 与框架选型。"},
    {"id": "xiaolin-tujie-agent", "title": "小林：图解 Agent", "category": "Agent 面试题", "source": "小林面试笔记AI/tujie-agent/《图解 Agent》.md",
     "about": "图解式 Agent 长文合集：Agent 概念、OpenClaw、RAG 图解、GraphRAG/LightRAG、Harness/Loop/Graph Engineering。"},
    {"id": "xiaolin-tujie-claude-code", "title": "小林：图解 Claude Code", "category": "产品与框架拆解", "source": "小林面试笔记AI/tujie-claude-code/《图解 Claude Code》.md",
     "about": "图解 Claude Code 实战与源码解析合集：CLAUDE.md、Skills、Subagents、MCP、上下文压缩、记忆机制与多 Agent。"},
    {"id": "xiaolin-coding", "title": "小林：AI 编程面试题", "category": "大模型面试题", "source": "小林面试笔记AI/coding/《AI 编程面试题》.md",
     "about": "从验收标准、上下文和任务拆分读到代码审查、调试与会话交接。按小林原站题序整理，每题配本站案例和原文链接。"},
    {"id": "xiaolin-tujie-codex", "title": "小林：图解 Codex", "category": "产品与框架拆解", "source": "小林面试笔记AI/tujie-codex/《图解 Codex》.md",
     "about": "用四篇学习笔记串起项目配置、任务执行、工具循环与跨会话记忆，每篇附小林原文。"},
    {"id": "agent-mianjing", "title": "Agent 面经", "category": "公司面经", "source": "agent面经/《Agent 面经》.md",
     "about": "大模型与 AI Agent 面试笔记合集：LLM 基础、Transformer、微调、Prompt、RAG、Agent 架构、Function Calling/MCP、记忆与 Multi-Agent。"},
    {"id": "hot200-extra", "title": "Hot 200 补充 100 题", "category": "后端与算法题",
     "source": "hot200-extra/README.md", "unit": "题",
     "about": "按力扣「精选算法 200 题」的展示顺序，收录第 101–200 位。100 道题均在本站 Hot 100 之外，17 道可对照企业高频题解。本站可直接阅读 Java、Python 实现，力扣原题标为会员题。"},
    {"id": "company-topics", "title": "企业高频算法题库", "category": "企业题库",
     "source": "company-topics/企业高频题库.md",
     "about": "按公司汇总互联网技术岗考察的 LeetCode 题目热度（LeetcodeTop / CodeTop 面经整理），只列 Hot 100 之外的增量题：字节、阿里、腾讯、美团、百度、快手、Shopee、微软、猿辅导、Amazon 共 10 家，覆盖算法/后端/前端/客户端/数据/测试岗位。"},
    {"id": "ai-exam-index", "title": "AI 岗笔试真题导航（2026 大厂）", "category": "企业题库",
     "source": "外部面经参考/AI岗笔试真题导航.md",
     "about": "2026 年 3—10 月 13 家公司、约 97 套 AI/算法岗笔试公开题页的导航索引：按公司分章列出日期、岗位、题型、主要考点与原始链接；原题正文归原页作者，本模块不复制全文，适合先定位目标公司的笔试，再打开原页做题。另附 450 道已抽取且带答案的选择题，以及独立的 AI 机试题库（169 个题目页，其中 159 道 ACM 代码题：132 道 AI 岗机试、12 道 AI/Agent 手撕题和 25 道企业机试题）。"},
    {"id": "ai-agent-book", "title": "深入理解 AI Agent：设计原理与工程实践", "category": "大模型应用",
     "source": "ai-agent-book/ai-agent-book.md",
     "about": "李博杰《深入理解 AI Agent：设计原理与工程实践》中文版（Apache-2.0 开源，GitHub bojieli/ai-agent-book，固定提交 defacfb · v3.1）。以「Agent = LLM + 上下文 + 工具」为主线，10 章依次讲上下文工程、用户记忆与知识库、工具、Coding/通用 Agent、交互的观测与动作空间、Agent 评估、模型后训练、持续进化与多 Agent 协作，另附思考题参考答案与 100 余幅插图；建议按章顺序精读。"},
]


# ----------------------------------------------------------------------------
# 为什么 HOT100_MODULE 不放进 LIBRARY_MODULES，而是单独定义？
#   · 章节来源不同：LIBRARY_MODULES 每条都对应一份可拆章的 Markdown 源文件，
#     而 hot100 没有单一源文档——build_hot100.PROBLEMS 的题目目录本身就是章节
#     清单，每道题即一章，由 build_hot100_module() 直接生成章节列表。
#   · 渲染方式不同：普通模块对 Markdown 走 split_chapters + 渲染，章节页是新生成
#     的 chapter-NN.html；hot100 的章节页直接复用 03-题解/ 下已有的题解 HTML
#     （章节 url 指向 ../03-题解/<题目目录>/…），不经过拆章与渲染流水线。
#   · source 必须是 None：build_library.build() 对 LIBRARY_MODULES 逐条执行
#     NOTES_ROOT / definition["source"] 去读文件，hot100 走独立分支
#     build_hot100_module()；一旦给它登记了 source，构建器就会误当普通模块读取。
#   · 进度与复习共用同一套记账：题目浏览与“完成一轮”由 study_server.py 以
#     module_id="hot100" 写入 content_events（view/complete + round_no），
#     因此书架模块页与 Hot 100 面板的进度始终一致——这正是保留独立 dict、
#     并固定 id="hot100" 的原因。
#   · unit="题"：卡片上显示“100 题”而不是“100 章”。
# ----------------------------------------------------------------------------

# Hot 100 不按 Markdown 章节拆分，而是由 build_hot100 的题目目录生成：
# 每道题即一个章节，章节页直接复用 03-题解 下的题解 HTML，
# 打开题目和完成一轮的记录会同步到书架的 content_events。
HOT100_MODULE = {
    "id": "hot100",
    "title": "Hot 100 算法刷题精讲",
    "category": "后端与算法题",
    "unit": "题",
    "source": None,
}

# 书架展示顺序：按“Java 后端主线 → 算法刷题 → 校招冲刺 → AI 主线 → 基础设施”
# 的学习路径显式排列，避免按登记先后随机出现。hot100 也放在算法刷题阶段。
MODULE_ORDER = [
    # Java 后端主线
    "java-core",
    "java-concurrency",
    "jvm",
    "operating-system",
    "computer-network",
    "computer-network-deep",
    "mysql",
    "redis",
    "java-web",
    "spring-family",
    "design-patterns",
    "message-queue",
    "distributed-basics",
    "microservices-highconcurrency",
    "devops",
    # 算法刷题
    "hot100",
    "hot200-extra",
    # 校招冲刺
    "interview-sprint",
    # AI 主线
    "python",
    "python-interview",
    "linux-minimal",
    "ai-math-review",
    "ai-basics",
    "machine-learning",
    "deep-learning",
    "transformer-rag-engineering",
    "lora",
    "rag",
    "langchain",
    "xiaolin-rag",
    "xiaolin-tools",
    "xiaolin-llm",
    "xiaolin-langchain",
    "xiaolin-coding",
    "agent-development",
    "mcp",
    "xiaolin-agent",
    "xiaolin-tujie-agent",
    "agent-mianjing",
    "xiaolin-tujie-claude-code",
    "xiaolin-tujie-codex",
    "agent-cli",
    "deepseek-harness",
    "ai-agent-book",
    # Agent 岗位面经（外部整合）
    "agent-real-interviews",
    "ai-agent-coding-interview",
    "agent-quiz-recital",
    "agent-backend-interview",
    "agent-interview-advanced",
    "agent-project-practice",
    "agent-tech-interview",
    "agent-interview-guide",
    # 系统与基础设施
    "ai-infra",
    "compiler-interview",
    # 企业题库 / AI 岗笔试导航
    "ai-exam-index",
]

# ----------------------------------------------------------------------------
# 以后往登记表里加字段时的注意点：
#   · 消费方全部按字面键名读取，about/source/category/id/title/unit 一字不能改名；
#     新增可选字段（如自定 unit）也必须同步更新 build_library.py 的消费处——
#     模块页模板与 manifest 用的是 **definition 展开，新字段会原样进入
#     manifest.json 并流向 study_server 的 valid_content() 等下游，不更新消费处
#     就会出现“登记了却没生效”或“生成正常但校验失败”两类问题。
#   · 改动 id 会切断 manifest → content_events 的历史关联与旧路由；删除条目会
#     让 check_hot100.py 的模块数断言（条数 + 1）翻车。两类改动都要连同重建与
#     全量校验一起做。
# ----------------------------------------------------------------------------
