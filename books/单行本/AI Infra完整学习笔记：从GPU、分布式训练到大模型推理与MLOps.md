# AI Infra 完整学习笔记：从 GPU、分布式训练到大模型推理与 MLOps

> 目标：建立完整的 AI Infrastructure 工程知识体系，讲清从硬件、单卡性能、分布式训练到大模型推理、集群调度、可观测性与成本优化的核心原理、数学直觉与排障方法。  
> 定位：面向 AI Infra、ML Platform、分布式训练、推理引擎与大模型工程岗位，重原理、重实战、重选型与排障。  
> 约定：除特别说明外，模型参数量与算力（TFLOP/s）、带宽（GB/s、TB/s）按十进制估算，显存/内存容量（GB/GiB）在工程估算中取整数便于心算与面试白板推导。

## 目录

- [1. AI Infra 是什么](#1-ai-infra-是什么)
- [2. AI Infra 岗位知识地图](#2-ai-infra-岗位知识地图)
- [3. Linux 与系统基础](#3-linux-与系统基础)
- [4. CPU、内存、存储与网络](#4-cpu内存存储与网络)
- [5. GPU 与 CUDA 基础](#5-gpu-与-cuda-基础)
- [6. 单卡训练性能分析](#6-单卡训练性能分析)
- [7. 分布式系统基本概念](#7-分布式系统基本概念)
- [8. 分布式训练](#8-分布式训练)
- [9. 大模型并行策略](#9-大模型并行策略)
- [10. 通信、NCCL 与集群网络](#10-通信nccl-与集群网络)
- [11. 数据流水线与存储](#11-数据流水线与存储)
- [12. 实验追踪、模型注册与 MLOps](#12-实验追踪模型注册与-mlops)
- [13. 模型推理基础](#13-模型推理基础)
- [14. 大语言模型推理](#14-大语言模型推理)
- [15. 推理服务架构](#15-推理服务架构)
- [16. Docker、Kubernetes 与 GPU 调度](#16-dockerkubernetes-与-gpu-调度)
- [17. 可观测性与故障排查](#17-可观测性与故障排查)
- [18. 可靠性、安全与多租户](#18-可靠性安全与多租户)
- [19. 成本与容量规划](#19-成本与容量规划)
- [20. 常见技术栈与选型](#20-常见技术栈与选型)
- [21. 完整项目：从训练到推理服务](#21-完整项目从训练到推理服务)
- [22. 高频面试问题](#22-高频面试问题)
- [23. 学习路线](#23-学习路线)
- [24. 一页速记](#24-一页速记)
- [25. 关联笔记与官方资料](#25-关联笔记与官方资料)

---

## 1. AI Infra 是什么

AI Infra（AI Infrastructure）是支撑机器学习和大模型从数据采集、清洗、训练、评估到模型发布、在线推理和持续迭代的一整套软硬件基础设施。

```mermaid
flowchart LR
    D["数据采集与存储"] --> P["清洗 / 特征 / 分片"]
    P --> T["分布式训练"]
    T --> E["离线评估与实验追踪"]
    E --> R["模型注册与发布"]
    R --> S["在线 / 批量推理"]
    S --> O["可观测性与反馈"]
    O --> D
```

算法团队通常盯着“模型结构怎么改、损失函数怎么调、评测集能涨几个点”，而 AI Infra 团队要解决的是另一半同样决定成败的问题——**怎么让模型在真实硬件上跑得动、跑得快、挂了能接着跑、上线后扛得住流量还不把预算烧穿**：

- **供数与算力**：数据怎么稳定喂给 GPU，不让几万元一块的卡大部分时间在等磁盘和 CPU；
- **扩展性**：单卡装不下的模型怎么切到多卡、多机，且扩展效率不至于掉一半；
- **可靠性**：跑了三天的 64 卡训练任务半夜挂了一台机器，怎么在几分钟内无损续训；
- **推理效率**：模型上线后，怎么在首字延迟（TTFT）、吐字速度（TPOT）和单卡吞吐之间拿到最优性价比；
- **可追溯与治理**：线上回复突然变差或报 500 时，能不能在五分钟内查清当时跑的是哪份代码、哪版权重、哪版分词器，并一键回滚。

### 1.1 AI Infra 与传统后端 / 云原生的区别

AI Infra 建立在操作系统、网络、存储、容器与分布式系统之上，但工作负载的脾气和传统微服务完全不同。拿传统后端的经验直接套 AI 集群，往往会踩大坑（比如按 CPU 80% 做自动扩容，或者直接用 K8s 默认调度器跑分布式训练）：

| 维度 | 传统后端 / 微服务 | AI Infra（训练与大模型推理） |
|---|---|---|
| 核心稀缺资源 | CPU、内存、磁盘 I/O | GPU 算力、HBM 显存容量与带宽、NVLink/RDMA 网络 |
| 任务形态 | 短请求、无状态为主、2 秒水平扩缩 | 训练持续数小时至数周、强同步；推理冷启动慢（1~5 分钟） |
| 状态与容错 | 单请求失败直接重试或切副本 | 训练是强一致状态机，靠 Checkpoint 恢复；单卡慢会拖慢全集群 |
| 内存特征 | 相对稳定、按请求分配 | 训练存参数/梯度/优化器/激活；LLM 推理有动态增长的 KV Cache |
| 发布门禁 | 单测、接口正确性、P99 延迟 | 系统 SLO + 模型质量评测 + 数据/分词器/模板版本一致性 |

### 1.2 常见岗位方向

实际招聘里很少有人一个人把整条栈全包了，AI Infra 通常细分为六个方向，面试准备时可以挑 1~2 个做深、其余做到能对话：

| 方向 | 核心职责 | 关键技术 |
|---|---|---|
| 训练框架 / 分布式训练 | 让大模型跑得下、跑得快、挂了能恢复 | PyTorch DDP/FSDP、DeepSpeed、Megatron、NCCL |
| GPU / CUDA 性能工程 | 榨干硬件算力与带宽，写/调高性能算子 | CUDA、Triton、FlashAttention、Nsight Profiler |
| 推理平台 / 引擎 | 降低单 Token 成本与尾延迟，提升吞吐 | vLLM、SGLang、TensorRT-LLM、KV Cache、量化 |
| 集群调度 / 云原生 | 提高集群利用率，做好多租户与拓扑感知 | Kubernetes、Device Plugin、Volcano/Kueue、Slurm |
| 数据基础设施 | PB 级语料清洗、去重、分片与高速流式读取 | 对象存储、Parquet/WebDataset、Ray Data、Spark |
| ML Platform / MLOps | 实验追踪、模型注册、CI/CD、可观测性与 FinOps | MLflow、Argo/Airflow、Prometheus、OpenTelemetry |

### 1.3 看清一轮训练的时间都花在哪（阿姆达尔定律算账）

做性能优化的第一条铁律：**先拆时间，再动手**，千万别凭直觉换更贵的卡。一个训练 Step 拆开看，通常由“数据读取与预处理 → H2D 拷贝 → 前向计算 → 反向与梯度同步 → 优化器更新”五段构成。

拿一个真实排障里极常见的数字算笔账（**阿姆达尔定律，Amdahl's Law**）：假设一轮 Step 总耗时 **100 ms**，其中 DataLoader 读小文件和 CPU 解码占了 **60 ms**（占比 $1-p = 0.6$），GPU 实际计算只占 **40 ms**（占比 $p = 0.4$）。此时如果你把显卡换成算力 4 倍的旗舰卡（$s = 4$），GPU 计算从 40 ms 缩到 10 ms，整步耗时是多少？

$$T_{\text{new}} = 60 + \frac{40}{4} = 70\text{ ms}, \qquad \text{总加速比} = \frac{1}{(1-p) + p/s} = \frac{1}{0.6 + 0.4/4} \approx \mathbf{1.43\times}$$

花了四倍的硬件钱，训练只快了 43%——就算把 GPU 换成无限快（$s \to \infty$），总加速比也死死卡在 $1 / 0.6 = 1.67\times$。反过来，如果你花半天把小文件打成 Shard 并调好 `num_workers`，把供数耗时从 60 ms 压到 10 ms，哪怕一块新卡都不买，整步耗时也能直接降到 50 ms（**2 倍提速**）。这就是为什么 AI Infra 的起点永远是看清整条链路的耗时占比。

上线或排障时，可以先对照下面这张**症状 → 第一反应命令**速查表定位大方向：

| 常见现象 | 最可能瓶颈 | 第一条排查命令 / 动作 |
|---|---|---|
| `GPU-Util` 在 `0% ~ 100%` 锯齿状剧烈抖动 | DataLoader 供数阻塞或每步隐蔽 CPU 同步 | `py-spy` 抓火焰图 + PyTorch Profiler 看 `aten::item` |
| `GPU-Util` 稳在 `99%`，但 MFU 只有 `10%~15%` | 算子过碎、未开混合精度或严重 Memory-bound | 查 BF16/FlashAttention、`torch.compile` 与 Batch Size |
| Step 耗时平时 200 ms，每隔 50 步卡顿 5 秒 | 同步写 Checkpoint、磁盘 Swap 或 Page Cache 回收 | `vmstat 1` 看 `si/so`，检查是否同步落盘 |
| 8 卡总吞吐只有单卡的 3~4 倍 | 跨机走了慢速以太网、存在 Straggler 或未用 `no_sync()` | `NCCL_DEBUG=INFO` + `nccl-tests` 测 `busbw` |

<!--lab:infra-step-->

---

## 2. AI Infra 岗位知识地图

AI Infra 涉及的组件名字多到让人眼花，但剥掉包装后其实只有两条主线：**训练链路（数据 → GPU → 网络 → Checkpoint）**与**推理链路（请求 → 调度 → 计算/KV Cache → 返回）**，再加底下共同的**系统/调度/可观测性**底座。

```mermaid
flowchart LR
    ROOT["AI Infra 知识地图"]
    ROOT --> SYS["1. 系统与硬件底座"]
    ROOT --> TRN["2. 分布式训练"]
    ROOT --> INF["3. 模型推理与服务"]
    ROOT --> OPS["4. 平台与稳定性"]

    SYS --> S1["Linux / 网络 / 存储"]
    SYS --> S2["GPU 架构 / CUDA / Roofline"]

    TRN --> T1["DDP / FSDP / ZeRO"]
    TRN --> T2["TP / PP / SP / EP"]
    TRN --> T3["NCCL / NVLink / RDMA"]

    INF --> I1["Prefill & Decode / KV Cache"]
    INF --> I2["PagedAttention / Continuous Batching"]
    INF --> I3["量化 / 推测解码 / Serving 网关"]

    OPS --> O1["数据分片 / MLOps / Registry"]
    OPS --> O2["K8s GPU / Gang Scheduling"]
    OPS --> O3["观测 / Checkpoint / 成本规划"]
```

### 2.1 推荐学习顺序

别一上来就去背几十个开源平台的名字，也别一上来就啃 Megatron 源码。按“**从单机到集群、从训练到推理、从能跑到稳跑**”的顺序推进，每一层都能立刻动手验证：

```text
Linux / 存储 / 网络基础（会看 top/iostat/dmesg/nvidia-smi）
  → GPU 架构与 PyTorch 单卡 Profiling（会算 Roofline、显存和 MFU）
  → 分布式概念与 DDP（跑通多卡、理解 Bucket 重叠与 Collective）
  → FSDP / ZeRO 与 3D 并行（TP/PP/CP/EP）+ NCCL 拓扑排障
  → LLM 推理（KV Cache / PagedAttention / Continuous Batching / 量化）与 Serving 架构
  → Docker / Kubernetes GPU 调度（Device Plugin / Gang Scheduling / MIG）
  → MLOps、可观测性、容灾演练与成本容量规划
```

### 2.2 把系统看成一条“供给链”

无论是训练读样本，还是线上处理推理请求，系统本质上都是一条串联流水线：**存储读取 → CPU 解码/预处理 → 内存队列 → GPU 计算**。整条链路的稳态吞吐永远等于**最慢那一环的吞吐**。

举个具体例子：假设训练图像分类模型时，各环节的极限处理能力如下：
- **对象存储 / 本地 NVMe 读取**：能稳定吐出 `800 MB/s`（按每张图 200 KB 算，约 **4,000 张/秒**）；
- **CPU 解码与数据增强**（4 个 Python Worker 跑 Pillow Resize + 随机裁剪）：每核每秒只能解 30 张，4 个核合计 **120 张/秒**；
- **GPU 前向+反向计算**：BF16 满载能吃下 **400 张/秒**。

系统跑起来后你会看到一个非常典型的现象：**存储 → CPU 之间的缓冲区长期是满的，而 CPU → GPU 之间的预取队列长期是空的**，GPU 利用率在 30% 左右剧烈抖动，整机吞吐死死钉在 **120 张/秒**。此时给对象存储加带宽、或者把单卡升级成双卡，吞吐纹丝不动；只有把瓶颈段（CPU 解码）换成多进程 + DALI/TurboJPEG 或离线预缩放，吞吐才会立刻跳到 400 张/秒。记住这个排查直觉：**哪一段前面的队列常满、后面的队列常空，瓶颈就在那一段**。

<!--lab:infra-supply-->

---

## 3. Linux 与系统基础

AI 任务最终都是跑在 Linux 上的普通进程（只是多打开了 `/dev/nvidia*` 设备文件）。不会看操作系统指标，遇到“训练越跑越慢”“进程半夜没留 traceback 就没了”时，就只能靠猜和重启。

### 3.1 进程、线程、Python GIL 与 `fork` 陷阱

- **进程**：拥有独立虚拟地址空间，是资源隔离和故障边界；子进程崩了不会直接把主进程内存写坏。
- **线程**：共享进程地址空间，切换轻，但共享对象要加锁。
- **Python GIL**：同一时刻只允许一个线程执行 Python 字节码。纯 Python 的 CPU 密集预处理（正则清洗、JSON 解析、分词循环）开多线程跑不满多核，必须用多进程（`DataLoader(num_workers>0)`）或 C++/Rust 扩展；但底层 C/CUDA 算子在执行期间会主动释放 GIL。
- **为什么 DDP 用多进程而非多线程**：PyTorch DDP 采用“**一张 GPU 一个进程**”，绕开 GIL 争抢，避免单进程调度多卡的 Python 锁开销，同时天然兼容跨机扩展。

在 PyTorch 多进程里有两个极高频的坑，几乎每个工程师都踩过：

1. **`fork` 写时复制（COW）导致的 Python 内存膨胀**：Linux 的 `fork()` 理论上共享父进程物理内存页，只有写入时才触发 Copy-on-Write（COW）。但 Python 对象头部有引用计数（`Py_REFCNT`）——哪怕子进程只是**只读遍历**父进程里一个 10 GB 的 `list[dict]` 样本索引，每次读取都会修改引用计数，进而触发 COW 把整页物理内存复制一份！开 8 个 DataLoader Worker，主内存瞬间从 10 GB 飙到 80 GB 直接触发 OOM Killer。
   - **解法**：把大索引表换成 `numpy.ndarray`、Arrow Table、SQLite 或 `mmap` 共享内存文件，避免在多进程里传递巨型 Python 容器对象。
2. **初始化 CUDA 后再 `fork` 直接报错**：CUDA Context 不能跨 `fork()` 继承，一旦主进程先调了 `torch.cuda.is_available()` 或把张量放上了 GPU，后面再 `fork` 子进程访问 CUDA 就会直接炸出 `RuntimeError: Cannot re-initialize CUDA in forked subprocess`。
   - **解法**：多进程推理或自定义多卡启动时，显式设置 `mp.set_start_method("spawn", force=True)`，或者在 `DataLoader` 里保证子进程只做 CPU 预处理、绝不碰 CUDA。

### 3.2 虚拟内存、Page Cache 与四类 OOM

Linux 给每个进程分配虚拟地址空间，按需映射到物理内存页。文件读取后会被内核缓存在空闲物理内存的 **Page Cache** 中：

- **冷读 vs 热读**：第 1 个 Epoch 读数据花了 10 分钟，第 2 个 Epoch 突然只花 2 分钟，往往不是代码变快了，而是数据集刚好全被缓存在 Page Cache 里。做 I/O 压测时必须先清缓存（测试机上 `echo 3 > /proc/sys/vm/drop_caches`）或使用超过内存容量的数据集，否则基准测试结果完全失真。
- **Swap 陷阱**：内存吃紧时内核会把冷页换出到磁盘（Swap）。训练进程一旦频繁换页，Step 耗时会出现几秒到几十秒的剧烈毛刺，生产训练节点通常直接 `swapoff -a` 关闭 Swap，宁可 OOM 报警也不要悄无声息地慢十倍。

<!--lab:infra-cache-->

AI 任务中常见的 **OOM 有四种来源**，排查时必须先分清死在哪一层：

| OOM 类型 | 典型现象 / 日志 | 常见原因与解法 |
|---|---|---|
| **CUDA OOM** | `torch.OutOfMemoryError: CUDA out of memory` | batch 过大、序列过长、激活未释放、显存碎片 → 降微批、开激活重算、分片、检查计算图泄漏（如把带梯度的 `loss` 存进列表） |
| **Linux OOM Killer** | 进程突然消失，退出码 `137`（128+9），`dmesg` 见 `Out of memory: Killed process` | CPU 内存耗尽（如 `fork` COW 膨胀、单进程加载 140 GB 权重）→ 降 worker、改用 `mmap`/共享内存 |
| **容器 cgroup OOM** | Pod 状态 `OOMKilled`（退出码 `137`），宿主机还有空内存 | 超过 K8s `limits.memory`（注意：容器内读大文件产生的 **Page Cache 也会计入 cgroup 内存统计**，在压力下会被回收，但匿名页超限会立刻被杀）→ 调大 limit 或减少常驻缓存 |
| **`/dev/shm` 空间不足** | `Bus error (core dumped)` 或 `Unexpected bus error encountered in worker` | Docker 默认 `/dev/shm` 仅 **64 MB**，PyTorch DataLoader 多进程通过共享内存传 Tensor → Docker 加 `--shm-size=16g`，K8s 挂载 `emptyDir(medium: Memory)` |

### 3.3 文件描述符、信号与优雅退出（SIGTERM 实战）

- **文件描述符（FD）**：打开的文件、Socket、Pipe 都占 FD。高并发推理网关或读取上万个分片文件时，很容易撞上默认的 `1024` 上限报 `OSError: [Errno 24] Too many open files`。生产容器通常通过 `ulimit -n 65536` 或宿主机 `LimitNOFILE` 放宽。
- **信号与优雅退出**：云上 Spot 实例被回收、K8s 滚动更新或集群调度器抢占低优训练任务时，都会遵循“**先礼后兵**”：先发 `SIGTERM`（15），等待 `terminationGracePeriodSeconds`（默认 30 秒，训练 Pod 通常配成 **180~300 秒**），超时还没退出就发 `SIGKILL`（9，无法捕获，直接强杀）。

下面是一段可以直接放进训练循环的 `SIGTERM` 优雅退出模板——收到信号后**不要在信号处理函数里直接写磁盘**（信号处理函数里做重 I/O 极易死锁），而是置一个标志位，等当前 Step 算完立刻落盘 Checkpoint 再安全退出：

```python
import signal
import sys
import torch

stop_requested = False

def _handle_sigterm(signum, frame):
    global stop_requested
    print(f"[Rank 0] Received signal {signum}, will save checkpoint after current step.", flush=True)
    stop_requested = True

signal.signal(signal.SIGTERM, _handle_sigterm)
signal.signal(signal.SIGINT, _handle_sigterm)

for step, batch in enumerate(train_loader):
    loss = train_one_step(batch)
    if stop_requested:
        save_checkpoint_atomic({"step": step, "model": model.state_dict()}, "/ckpt/latest.pt")
        print(f"[Rank 0] Emergency checkpoint saved at step {step}. Exiting cleanly.", flush=True)
        sys.exit(0)
```

配套的 K8s Pod 配置里必须把宽限期拉长，确保足够完成一次 Checkpoint 保存：
```yaml
spec:
  terminationGracePeriodSeconds: 300  # 给足 5 分钟完成异步落盘与清理
```

### 3.4 必会的 Linux 诊断工具箱与读数阈值

光背命令名字没用，关键是要看懂输出里哪一列亮红灯了：

| 怀疑方向 | 常用命令 | 重点看什么与异常阈值 |
|---|---|---|
| CPU 瓶颈 | `top -H` / `pidstat 1` / `py-spy top --pid <PID>` | 单核是否 100%、`%sys`（内核态）是否异常高（>20% 常是锁争抢或频繁系统调用） |
| 内存与调度 | `vmstat 1` / `free -h` / `dmesg -T \| grep -i oom` | `r`（运行队列）远大于核数、`si`/`so`（Swap 换入/换出）持续 > 0、`wa`（I/O 等待）> 15% |
| 磁盘 I/O | `iostat -xz 1` / `iotop` | `%util` 接近 100% 且 `await`（单次 I/O 等待）从 <1ms 飙到 >20ms、队列深度 `aqu-sz` 堆积 |
| 网络问题 | `ss -s` / `sar -n DEV 1` / `ethtool -S eth0` | `rx_dropped` / `tx_dropped` 增长、TCP `retrans/s` 飙升、网卡速率未协商到预期值 |
| GPU 状态 | `nvidia-smi dmon -s pucvmet` / `dcgmi dmon` | `sm` 利用率、`fb` 显存、`temp`/`pwr` 是否撞墙降频、`sbecc`/`dbecc` 显存错误 |

**三份真实排障现场的输出样例（一看就知道怎么读）**：

```text
# 1) vmstat 1 —— 看到 si/so 非零且 wa 高，说明内存吃紧开始换页、磁盘被拖垮
procs -----------memory---------- ---swap-- -----io---- -system-- ------cpu-----
 r  b   swpd   free   buff  cache   si   so    bi    bo   in   cs us sy id wa st
18  4 204800 112400   8192 412000  320  540  8420  9120 4210 9800 35 18 19 28  0
# 判读：r=18 排队严重，si=320 / so=540（KB/s）在疯狂 Swap，wa=28% CPU 空等 I/O

# 2) iostat -xz 1 —— 看到 nvme0n1 的 %util=99.4% 且 await=42.5ms，磁盘已彻底打满
Device            r/s     rMB/s   rrqm/s  %rrqm r_await rareq-sz  aqu-sz  %util
nvme0n1       4820.00     18.80     0.00   0.00   42.50     4.00   198.4  99.40
# 判读：rareq-sz=4.00 KB 说明全是 4KB 随机小读！总吞吐才 18.8 MB/s 就把 NVMe 打到 99.4%

# 3) ethtool -S eth0 | grep -E "drop|err|pause" —— 查网卡丢包与流控
     rx_dropped: 14285        # 持续增长 → 收包环缓冲区太小或软中断处理不过来
     rx_crc_errors: 0         # 非 0 → 光模块/网线/端口物理层故障
     tx_pause_ctrl_phy: 89320 # RoCE 网络里飙升 → 下游交换机发来大量 PFC 暂停帧，警惕拥塞
```

**生产 GPU 节点上线前的系统参数基线（`/etc/sysctl.conf` 与 `limits.conf`）**：
- `vm.swappiness = 0` 并配合 `swapoff -a`：彻底杜绝训练进程被换页导致秒级毛刺；
- `nofile 65536` / `nproc 65536`：防止高并发推理连接和上万个分片文件句柄耗尽；
- `net.core.somaxconn = 4096` 与 `net.ipv4.tcp_max_syn_backlog = 4096`：避免推理网关突发建连时丢弃 SYN 包；
- `py-spy record -o profile.svg --pid <PID> --duration 30`：生产环境**无需重启进程、几乎零侵入**抓取 Python 火焰图，是排查 DataLoader CPU 预处理慢的第一利器。

---

## 4. CPU、内存、存储与网络

### 4.1 性能瓶颈的四种类型

所有性能问题最终都能归到四类瓶颈之一，找错方向优化就会白忙活：

- **Compute-bound（计算受限）**：算子本身计算量极大（如大矩阵乘法 GEMM、LLM Prefill 阶段）。优化方向：用 Tensor Core、降精度（BF16/FP8）、换更高算力卡。
- **Memory-bound（显存带宽受限）**：计算简单但读写数据量大（如 LayerNorm、Softmax、逐元素激活、LLM Decode 阶段）。优化方向：算子融合（减少 HBM 读写次数）、量化压缩权重体积、增大 Batch 提高数据复用。
- **I/O-bound（供数受限）**：GPU 算完一批后空等磁盘、对象存储或 CPU 预处理。优化方向：合并小文件为 Shard、增加预取、离线预处理。
- **Latency-bound（延迟/调度受限）**：大量极小 Kernel 启动开销、频繁 CPU-GPU 同步（如每步 `loss.item()`）或网络小包往返。优化方向：CUDA Graph、算子融合、批量提交。

> **常见坑**：`nvidia-smi` 里的 `GPU-Util` 只表示过去采样窗口内“有多大比例的时间至少有一个 CUDA Kernel 在跑”，**不代表算力跑满了**。一个纯搬运数据或只占 1% SM 的 Kernel 也能让 `GPU-Util` 显示 99%。真正衡量算力利用率要看 Nsight 的 SM Occupancy / Tensor Core 活跃度，或者第 19 章的 MFU。

### 4.2 存储层次、小文件算账与 `pin_memory` DMA 路径

AI 系统的存储金字塔从快到慢、从贵到便宜依次为：

| 存储层级 | 典型带宽量级 | 容量量级 | 典型用途 |
|---|---|---|---|
| **GPU HBM** | 1.5 ~ 8 TB/s | 24 ~ 192 GB/卡 | 权重、梯度、优化器状态、激活、KV Cache |
| **主机内存（DDR5）** | 100 ~ 400 GB/s | 256 GB ~ 2 TB/机 | 数据解码缓存、Pinned Memory、CPU Offload |
| **本地 NVMe SSD** | 3 ~ 14 GB/s（单盘） | 数 TB ~ 数十 TB | 高速本地缓存、Checkpoint 异步落盘缓冲 |
| **并行文件系统（Lustre/GPFS）** | 数十 ~ 数百 GB/s（集群） | PB 级 | 多机共享训练数据集与 Checkpoint |
| **对象存储（S3/OSS/COS）** | 高聚合吞吐、高单次延迟 | 无限扩展 | 原始语料、分片数据集、模型制品归档 |

**算一笔 S3 小文件账，秒懂为什么要打包 Shard**：
假设有 500 GB 训练图片，存成 **1,000 万张 50 KB 散装小文件**。对象存储单次 HTTP GET 的首字节延迟（TTFB）通常在 **20 ms** 左右：
- 如果单线程逐个读，光等网络往返就要 $10^7 \times 0.02\text{ s} = 200{,}000\text{ s} \approx \mathbf{55.5\text{ 小时}}$，有效吞吐只有 $50\text{ KB} / 0.02\text{ s} = 2.5\text{ MB/s}$；就算开 64 并发，也会触发高频元数据鉴权、TLS 建连与限流（503 SlowDown），每百万次 GET 还要额外付请求费。
- 如果提前打包成 **5,000 个 100 MB 的 Shard**（如 WebDataset `.tar`），单次 GET 读满 100 MB 只要几百毫秒，20 ms 的 TTFB 摊薄到几乎可以忽略，轻松跑满单机 2~5 GB/s 的网卡下载带宽。

**数据进主机内存后，为什么还要开 `pin_memory=True`？**
普通 `malloc` 分配的主机内存是 **Pageable（可分页）** 的，操作系统随时可能把它的物理页换位置或换出到磁盘，因此 GPU 的 DMA 引擎不能直接去读它。对比两条拷贝路径：

```text
关闭 pin_memory（Pageable 内存）：
  CPU Pageable RAM ──(CPU 同步拷贝)──▶ CUDA 驱动临时 Pinned 缓冲区 ──(PCIe DMA)──▶ GPU HBM
  （多一次主机内存拷贝，且无法与 GPU 计算真正异步重叠）

开启 pin_memory=True + non_blocking=True（页锁定内存）：
  CPU Pinned RAM ──────────────────────(PCIe DMA 零 CPU 参与)──────────────────▶ GPU HBM
  （少一次拷贝，且 DMA 引擎在独立拷贝流里后台搬运，CPU 和 GPU 计算流可同时干活）
```

> **注意**：Pinned Memory 无法被操作系统换出，如果把整个几十 GB 数据集全锁成 Pinned Memory 会把宿主机内存锁死，只对 DataLoader 正在预取的少量 Batch 开启即可。

**30 行脚本实测 DataLoader 吞吐与 `pin_memory` 收益**（上线前先单独跑数据循环，别把 GPU 算力混在一起猜）：

```python
import time
import torch
from torch.utils.data import DataLoader, TensorDataset

# 模拟 2048 条样本，每条 3x224x224 FP32（约 600KB），总计 ~1.2GB
ds = TensorDataset(torch.randn(2048, 3, 224, 224), torch.randint(0, 1000, (2048,)))

for pin in (False, True):
    loader = DataLoader(ds, batch_size=64, num_workers=4, pin_memory=pin, persistent_workers=True)
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for x, y in loader:
        x = x.to("cuda", non_blocking=pin)
        y = y.to("cuda", non_blocking=pin)
    torch.cuda.synchronize()
    dt = time.perf_counter() - t0
    print(f"pin_memory={str(pin):5s} | 耗时={dt:.3f}s | 吞吐={len(ds)/dt:.0f} samples/s")
```

调参经验：`num_workers` 通常先从 **每张 GPU 配 4~8 个 CPU 核**起步（不要盲目开到 32，进程间通信和内存拷贝反而变慢）；同时开启 `persistent_workers=True` 避免每个 Epoch 结束时反复销毁重建子进程，`prefetch_factor=2` 或 `4` 足够抹平偶发抖动。

<!--lab:infra-loader-->

### 4.3 网络性能公式、RoCEv2 拥塞与 GPUDirect RDMA

衡量任意一次跨机数据发送耗时，最实用的心算模型是 **$\alpha$-$\beta$ 通信模型**：
$$T(M) = \alpha + \frac{M}{\beta}$$
其中 $\alpha$ 是**固定启动延迟**（建连/协议栈/RTT，RDMA 约 2~10 $\mu$s，TCP 约 30~100 $\mu$s），$M$ 是消息字节数，$\beta$ 是链路有效带宽（如 400 Gbps ≈ 50 GB/s）。

带两组数字感受一下差异（设 $\alpha = 10\,\mu\text{s}$，$\beta = 50\text{ GB/s}$）：
- **发 4 KB 小消息**：传输时间 $M/\beta = 4096 / (50 \times 10^9) \approx 0.08\,\mu\text{s}$，总耗时 $\approx 10.08\,\mu\text{s}$——**99% 的时间都花在固定延迟 $\alpha$ 上**，有效带宽只有 $4\text{ KB}/10\,\mu\text{s} = 0.4\text{ GB/s}$（不到硬件的 1%）。这就是为什么 DDP 要把零碎小梯度合并成 25 MB 的 Bucket 再发！
- **发 25 MB 大消息**：传输时间 $M/\beta = 25\text{ MB} / 50\text{ GB/s} = 500\,\mu\text{s}$，总耗时 $510\,\mu\text{s}$，链路利用率高达 **98%**。

**常见节点内与节点间互联**：
- **节点内**：PCIe Gen4 x16 双向约 64 GB/s，Gen5 x16 约 128 GB/s；**NVLink / NVSwitch**（A100 600 GB/s、H100 900 GB/s 双向），高出一个数量级。
- **节点间**：传统 TCP 经过内核协议栈和多次内存拷贝，吃光 CPU 且抖动大；大规模集群普遍采用 **RDMA（Remote Direct Memory Access）**，分为两大路线：
  - **InfiniBand（IB）**：从物理层到链路层原生基于信用（Credit-based）的无损低延迟网络，超算和万卡集群主流，但交换机与网卡生态封闭、价格高。
  - **RoCEv2（RDMA over Converged Ethernet v2）**：跑在标准以太网上，成本更低，但以太网天生允许丢包，而 RDMA 对丢包极其敏感（一丢包触发 Go-Back-N 重传，吞吐瞬间腰斩）。因此 RoCEv2 必须配 **ECN（显式拥塞通知）+ PFC（基于优先级的流控）**：
    - 理想情况下，交换机队列超过 ECN 水位时先给包打标记，接收端回 CNP 通知发送端降速；
    - 如果来不及降速，交换机发 **PFC PAUSE 帧**强行叫停上游发包，防止丢包；
    - **PFC 死锁与队头阻塞风险**：一旦某台接收机故障或慢消费，PFC PAUSE 帧会沿交换机逐跳反压，引发“**PFC 风暴（Pause Storm）**”甚至形成环形依赖死锁，把整张无损网络上的无关流量一起卡死。因此 RoCE 集群必须调好 ECN 水位（让 ECN 永远早于 PFC 触发）并开启交换机 PFC Watchdog。

**GPUDirect RDMA（GDR）如何绕过 CPU 与主机内存**：
没有 GDR 时，跨机传 GPU 显存必须走 `GPU HBM → PCIe → Host RAM → 网卡 → 网络 → 对端 Host RAM → PCIe → 对端 GPU HBM`。开启 **GPUDirect RDMA** 后，GPU 把一段显存通过 **PCIe BAR1** 地址空间暴露出来，同一 PCIe Switch 下的 RDMA 网卡直接通过 Peer-to-Peer（P2P）DMA 读写 GPU 显存，彻底跳过主机内存和 CPU：

```mermaid
flowchart LR
    subgraph NodeA["节点 A"]
        GA["GPU 0 HBM"] -->|"PCIe BAR1 P2P DMA"| PA["PCIe Switch"]
        PA --> NA["RDMA NIC 0"]
    end
    NA -->|"IB / RoCEv2 无损网络"| NB["RDMA NIC 0"]
    subgraph NodeB["节点 B"]
        NB --> PB["PCIe Switch"]
        PB -->|"PCIe BAR1 P2P DMA"| GB["GPU 0 HBM"]
    end
```

要让这条路径真正生效，宿主机需加载 `nvidia-peermem` 内核模块（或较新内核的 DMA-BUF），并且 GPU 与对应网卡最好挂在**同一个 PCIe Switch 和同一个 NUMA 节点下**——跨 CPU Socket 走 UPI/QPI 总线会让 GDR 带宽大幅缩水。

**双路服务器上的 NUMA（非统一内存访问）绑定实战**：
一台 8 卡服务器通常有 2 颗物理 CPU（NUMA Node 0 和 Node 1），每颗 CPU 直连一半主机内存、4 张 GPU 和 4 张网卡。如果跑在 NUMA 0 上的 DataLoader Worker 去读写 NUMA 1 的内存，或者把数据喂给挂在 NUMA 1 的 GPU 4~7，数据就要跨过两颗 CPU 之间的 UPI 互联总线，延迟暴涨且互相挤占带宽。生产启动脚本常配合 `numactl` 做亲和绑定：

```bash
# 查看本机 NUMA 节点与 CPU/内存分布
numactl --hardware

# 将绑定 GPU 0..3 的训练进程固定在 NUMA Node 0 的 CPU 与本地内存上运行
numactl --cpunodebind=0 --membind=0 python train_worker.py --local_rank 0
```

---

## 5. GPU 与 CUDA 基础

### 5.1 GPU 为什么适合深度学习

CPU 把大量晶体管花在分支预测、乱序执行和大容量缓存上，适合复杂逻辑和低延迟串行任务；GPU 把绝大多数晶体管做成成千上万个计算核心（CUDA Core + Tensor Core），并配备超高带宽的 HBM，适合把一个大矩阵切碎后**成千上万线程同时做相同运算**。

CUDA 采用 **SIMT（Single Instruction, Multiple Threads）** 执行模型，线程组织层级为：

```text
Grid（一次 Kernel 启动的全部线程）
  └── Thread Block（调度到同一个 SM 上，共享 Shared Memory）
        └── Warp（32 个线程，硬件最小调度与执行单元）
              └── Thread（单个执行流，拥有私有 Register）
```

写或分析 CUDA Kernel 时有两个最基础的硬件约束：

1. **分支发散（Warp Divergence）**：同一个 Warp 的 32 个线程在硬件上锁步执行。如果代码里写了 `if (tid % 2 == 0) ... else ...`，硬件必须先屏蔽一半线程跑 `if`，再屏蔽另一半跑 `else`，吞吐直接减半。
2. **合并访存（Memory Coalescing）**：GPU 访问 HBM 按固定大小的扇区（通常 32B/128B 缓存行）读取。如果一个 Warp 内相邻线程访问**连续对齐的地址**，一次内存事务就能喂饱所有线程；如果步长很大或随机跳跃，一次 Warp 访存会拆成多次内存事务，带宽利用率暴跌。

<!--lab:infra-warp-->

### 5.2 GPU 内存层次、Occupancy 与算子优化本质

| 内存层级 | 作用域 | 延迟（相对） | 带宽（相对） | 特点 |
|---|---|---|---|---|
| **Register（寄存器）** | 单线程私有 | ~1 cycle | 最高 | 用太多会降低每个 SM 同时驻留的线程数（Occupancy 下降） |
| **Shared Memory / L1** | 同 Block 共享 | ~20-30 cycles | 极高 | 程序员可显式控制的片上 SRAM（通常几十到两百 KB/SM） |
| **L2 Cache** | 全 GPU 共享 | ~200 cycles | 高 | 硬件自动管理，容量几十 MB |
| **Global Memory（HBM）** | 全 GPU 共享 | ~400+ cycles | 1.5 ~ 8 TB/s | 主显存，容量 24 ~ 192 GB，带宽是绝大多数非矩阵算子的瓶颈 |

理解 GPU 性能调优，还要抓住三个硬件底层机制：

1. **用高 Occupancy 隐藏访存延迟（Latency Hiding）**：CPU 靠大缓存和乱序执行降低单线程延迟，GPU 则靠“**人海战术**”——每个 SM 上同时驻留几十个 Warp。当 Warp 0 发出 HBM 读请求需要等 400 个周期时，SM 调度器零开销立刻切去执行 Warp 1、Warp 2……只要活跃 Warp 够多（Occupancy 够高），400 周期的访存延迟就被彻底藏在了计算背后。
2. **Shared Memory Bank Conflict（存储体冲突）**：片上 Shared Memory 物理上被切成 **32 个 Bank**（每 4 字节轮流落入一个 Bank）。如果一个 Warp 的 32 个线程恰好同时读写**同一个 Bank 的不同地址**，硬件只能把这次访问串行化成 32 次，片上带宽瞬间暴跌。手写矩阵转置或 Triton/CUDA Kernel 时，常见的技巧是给 Shared Memory 二维数组每行多加 1 列 Padding（如 `tile[32][33]`），错开列访存的 Bank 编号。
3. **分块（Tiling）与 FlashAttention 的本质**：以标准 Attention $\text{Softmax}(QK^\top / \sqrt{d}) V$ 为例，如果序列长度 $N = 8192$，中间注意力分数矩阵 $S = QK^\top$ 的大小是 $8192 \times 8192 \times 2\text{ B} = 128\text{ MB}$（单头单样本！），根本放不进几百 KB 的 SRAM，朴素实现只能把 $S$ 写回 HBM、读出来算 Softmax 再写回 HBM、再读出来乘 $V$——HBM 读写量高达 $O(N^2)$。**FlashAttention** 并没有减少任何浮点运算，而是把 $Q, K, V$ 切成小块（Tile）搬进片上 SRAM，利用 **Online Softmax** 增量维护局部最大值和归一化分母，在片上一次性算完直接写出最终结果，把 HBM 访问量降到 $O(N^2 d^2 / M)$（$M$ 为 SRAM 容量），速度和显存同时起飞。

> **Tensor Core 维度对齐小贴士**：调用 BF16/FP16 Tensor Core 时，矩阵的 $(M, N, K)$ 维度尽量对齐到 **8 或 16 的倍数**（FP8 对齐到 16/32，大矩阵对齐到 64/128）。比如词表大小 `vocab_size=50257` 如果直接送进输出投影层，往往无法命中最高效的 cuBLASLt Tensor Core Kernel；补齐到 `50304`（64 的倍数）常常能白白提速 10%~20%。

**20 行 Triton 代码看懂“算子融合”到底长什么样**：
不需要一上来就啃几百行 C++ CUDA，用 OpenAI **Triton** 写一个把 `y = ReLU(x + bias)` 融合成**单次 HBM 读写**的 GPU Kernel，就能直观看到“分块（Block）+ 合并访存 + 片上计算”是怎么落地的：

```python
import torch
import triton
import triton.language as tl

@triton.jit
def fused_add_relu_kernel(x_ptr, b_ptr, out_ptr, n_elements, BLOCK_SIZE: tl.constexpr):
    pid = tl.program_id(axis=0)                               # 当前 Block 编号
    offsets = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)     # 连续对齐地址 → 触发合并访存
    mask = offsets < n_elements                               # 边界保护，防止越界触发 Xid 31
    x = tl.load(x_ptr + offsets, mask=mask)                   # 1 次 HBM 读 x
    b = tl.load(b_ptr + offsets, mask=mask)                   # 1 次 HBM 读 b
    y = tl.maximum(x + b, 0.0)                                # 在片上寄存器直接完成 Add + ReLU
    tl.store(out_ptr + offsets, y, mask=mask)                 # 仅 1 次 HBM 写回（省去中间张量）

def fused_add_relu(x: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    out = torch.empty_like(x)
    grid = lambda meta: (triton.cdiv(x.numel(), meta["BLOCK_SIZE"]),)
    fused_add_relu_kernel[grid](x, b, out, x.numel(), BLOCK_SIZE=1024)
    return out
```

### 5.3 Roofline 模型：一眼看穿算力瓶颈还是带宽瓶颈

**Roofline 模型**把一个算子的性能上限画成两条线的交界（屋顶）：

- **算术强度（Arithmetic Intensity, AI）**：每搬运 1 字节数据能做多少次浮点运算：
  $$\text{AI} = \frac{\text{FLOPs}}{\text{Bytes}}$$
- **硬件拐点（Ridge Point）**：硬件峰值算力与显存带宽的比值：
  $$\text{Ridge Point} = \frac{\text{Peak FLOP/s}}{\text{Peak Bandwidth (B/s)}}$$

举个干净的整数例子：假设一张卡的 BF16 峰值算力是 **300 TFLOP/s**，显存带宽是 **2 TB/s**，那么它的算力拐点是：
$$\text{Ridge Point} = \frac{300 \times 10^{12}}{2 \times 10^{12}} = 150 \text{ FLOP/Byte}$$

- 如果某个算子的 $\text{AI} < 150$（例如 `ReLU`、`LayerNorm`、batch=1 的矩阵向量乘 GEMV，AI 往往只有 1~10），它落在斜坡上，是 **Memory-bound**，实测算力上限为 $\text{AI} \times 2\text{ TB/s}$，再怎么加计算单元也没用，只能**提高数据复用（增大 batch / 分块）或做算子融合**。
- 如果 $\text{AI} \ge 150$（例如大 batch 的矩阵乘法 GEMM），它落在平顶上，是 **Compute-bound**，此时应关注 Tensor Core 利用率、Shape 对齐（如 8/16 的倍数）和低精度格式。

<!--lab:infra-roof-->

用 10 行 Python 就能直观看到 **GEMM（大 Batch / Prefill）** 和 **GEMV（Batch=1 / Decode）** 在算术强度上的巨大差距（假设 $H = 4096$，BF16 每元素 2 字节）：

```python
H = 4096
for batch in (1, 16, 128, 1024):
    flops = 2 * batch * H * H                 # [B, H] @ [H, H] 的乘加次数
    bytes_io = 2 * (batch * H + H * H + batch * H)  # 读 X、读 W、写 Y（BF16=2B）
    ai = flops / bytes_io
    bound = "Compute-bound" if ai >= 150 else "Memory-bound"
    print(f"B={batch:4d} | AI={ai:6.1f} FLOP/B | {bound}")
```

运行结果：`B=1` 时 $\text{AI} \approx 1.0$（纯带宽受限），`B=128` 时 $\text{AI} \approx 120$，`B=1024` 时 $\text{AI} \approx 683$（稳稳进入算力受限区）。这就是为什么推理要拼命凑 Batch。

### 5.4 Tensor Core 与低精度数值格式

Tensor Core 是专门执行小矩阵乘加（如 $16 \times 16$）的硬件单元，吞吐比普通 CUDA Core 高一个数量级。不同精度的核心权衡在于**表示范围（指数位）**与**精度（尾数位）**：

| 格式 | 比特分配（符号/指数/尾数） | 动态范围 | 典型用途与注意点 |
|---|---|---|---|
| **FP32** | 1 / 8 / 23 | 极大 | 优化器主权重（Master Weights）、累加器、数值敏感算子（Softmax/Norm） |
| **TF32** | 1 / 8 / 10 | 同 FP32 | Ampere 及以上 GPU 自动加速 FP32 矩阵乘，无需改代码，精度略降 |
| **BF16** | 1 / 8 / 7 | 同 FP32 | **大模型训练首选**。指数位与 FP32 相同，极少溢出，通常无需 Loss Scaling |
| **FP16** | 1 / 5 / 10 | 较小（最大 65504） | 推理与旧卡训练；训练时梯度易下溢为 0，必须配合 **Dynamic Loss Scaling** |
| **FP8 (E4M3/E5M2)** | 1/4/3 或 1/5/2 | 较窄 | Hopper/Blackwell 硬件原生支持，训练和推理需配合每张量/每块缩放因子 |
| **INT8 / INT4** | 整数 | 依赖量化 scale | 主要用于推理量化，减少权重显存和 HBM 读取量 |

FP16 训练开启 **Loss Scaling** 的原理很简单：反向传播前把 Loss 乘以一个较大的缩放因子 $S$，把本来会下溢成 0 的小梯度整体抬高到 FP16 可表示区间；参数更新前再除以 $S$。如果发现梯度上溢出现 `Inf/NaN`，就跳过本步更新并缩小 $S$。

<!--lab:infra-scale-->

### 5.5 CUDA 软件栈与环境自检

```text
AI 框架（PyTorch / JAX / vLLM）
  → 高性能算子库（cuBLAS / cuDNN / FlashAttention / NCCL）
    → CUDA Runtime / Driver API
      → NVIDIA 宿主机驱动（Driver）
        → GPU 硬件
```

> **高频排障点**：`nvidia-smi` 右上角显示的 `CUDA Version` 是**当前驱动最高支持的 CUDA 版本**，不是你环境里 PyTorch 实际链接的 CUDA Runtime 版本。容器里运行 `torch.version.cuda` 才是框架实际用的版本；只要宿主机驱动版本 ≥ 容器内 CUDA Runtime 要求的最低驱动版本，就能兼容运行。

```python
import torch

print("PyTorch:", torch.__version__)
print("PyTorch CUDA runtime:", torch.version.cuda)
print("CUDA available:", torch.cuda.is_available())
if torch.cuda.is_available():
    for i in range(torch.cuda.device_count()):
        p = torch.cuda.get_device_properties(i)
        print(f"GPU {i}: {p.name} | {p.total_memory / 1024**3:.1f} GiB | SM {p.major}.{p.minor}")
```

---

## 6. 单卡训练性能分析

单卡没跑顺之前，千万不要盲目上多卡。单卡阶段要把三件事搞清楚：**时间花在哪（Timeline）、显存花在哪（Memory）、算子效率够不够（Fusion/Compile）**。

### 6.1 训练 Step 时间线与 CUDA Stream 异步执行

一次标准训练 Step 的逻辑流如下：

```mermaid
flowchart LR
    A["DataLoader 取数"] --> B["H2D 拷贝"]
    B --> C["Forward"]
    C --> D["Loss"]
    D --> E["Backward"]
    E --> F["Optimizer Step"]
```

在 GPU 上，**CPU 发射 Kernel 是异步的**：CPU 把任务塞进 CUDA Stream 队列就立刻返回继续执行下一行 Python 代码，GPU 在后台按队列顺序执行。这带来两个关键工程实践：

1. **双缓冲重叠（Overlap）**：用 `pin_memory=True` 搭配 `tensor.to(device, non_blocking=True)`，可以在**独立拷贝流**把下一批数据从 CPU 搬到 GPU，同时计算流继续算当前批次，把 H2D 拷贝时间隐藏在计算后面。
2. **精确计时必须同步**：直接用 `time.time()` 包裹 GPU 代码往往只测到了“CPU 提交 Kernel 的耗时”。正确测 GPU 耗时应使用 `torch.cuda.Event(enable_timing=True)` 或在起止点调用 `torch.cuda.synchronize()`。但**训练主循环里切忌每步调用 `.item()` 或 `synchronize()`**，那会强行打断异步流水线，导致 GPU 出现大量空洞。

<!--lab:infra-stream-->

正确的 GPU 精确计时写法（不要用 `time.time()` 直接包 CUDA 算子）：

```python
import torch

start = torch.cuda.Event(enable_timing=True)
end = torch.cuda.Event(enable_timing=True)

torch.cuda.synchronize()          # 清空历史队列
start.record()
out = model(x)                    # 异步提交到默认 Stream
end.record()
torch.cuda.synchronize()          # 等该事件真正跑完再读耗时
print(f"Forward: {start.elapsed_time(end):.2f} ms")
```

### 6.2 训练显存组成与快速估算

单卡训练时，显存主要由四块构成：

```text
总显存 = 模型参数 + 梯度 + 优化器状态 + 激活值（Activations）+ 临时工作区与碎片
```

以最常见的 **BF16 混合精度 + AdamW** 训练一个参数量为 $\Phi$ 的模型为例（面试必背的 **16 字节法则**）：

| 组成部分 | 精度 | 每参数占用 | 7B 模型示例（$\Phi = 7 \times 10^9$） |
|---|---|---:|---:|
| 模型权重（前向/反向用） | BF16 | 2 B | 14 GB |
| 梯度（Gradients） | BF16 | 2 B | 14 GB |
| 优化器主权重（Master Weights） | FP32 | 4 B | 28 GB |
| Adam 一阶矩 $m$ + 二阶矩 $v$ | FP32 | 4 B + 4 B = 8 B | 56 GB |
| **静态模型状态合计** | — | **16 B** | **112 GB** |

这还没算**激活值（Activations）**！前向传播产生的中间激活必须保留到反向传播求导时使用，其大小大致正比于：
$$\text{Activations} \propto \text{Batch Size} \times \text{Seq Len} \times \text{Hidden Size} \times \text{Layers}$$

所以你可以立刻得出两个结论：
- 7B 模型全参微调光静态状态就要 ~112 GB，**单张 80 GB 卡哪怕 batch=1 也装不下**，必须用 FSDP/ZeRO 分片、LoRA 或 CPU Offload。
- 当静态状态装得下、但一拉长序列或增大 batch 就 OOM 时，瓶颈是激活值。拿标准 Transformer（隐藏维 $h$、头数 $a$、序列长 $s$、微批 $b$）的经典估算来说，单层前向需要保存的激活字节数（开启 FlashAttention、未重算时）大约是 $34 \cdot s \cdot b \cdot h$ 字节；以 7B 模型（$L=32, h=4096, s=4096, b=4$）算，光激活就要 $32 \times 34 \times 4096 \times 4 \times 4096 \approx \mathbf{73\text{ GB}}$！此时开启 **Gradient Checkpointing（激活重算）**——只存每层入口的激活，反向时重新算一遍该层前向，用 **~33% 的额外计算时间**把激活显存压低 5~10 倍。

**PyTorch 显存分配器的 `allocated` vs `reserved` 与碎片排查**：
PyTorch 为了避免每次创建张量都调用极慢的 `cudaMalloc`，内部维护了一个 **Caching Allocator**。用 `torch.cuda.memory_allocated()` 看到的是张量实际占用，而 `torch.cuda.memory_reserved()`（也就是 `nvidia-smi` 里看到的显存）是 PyTorch 向驱动申请并缓存起来的总池子。
- **典型假象**：`nvidia-smi` 显示占了 78 GB，报错信息却写着 `Tried to allocate 2.00 GiB (76.5 GiB reserved in total, 62.0 GiB allocated)`——明明还有 14 GB 闲着却 OOM，这就是**显存碎片**（连续大块被不同生命周期的小张量切碎了）；
- **排障与缓解**：① 设环境变量 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` 让分配器用虚拟内存动态拼接显存页；② 用 `torch.cuda.memory._record_memory_history()` 录制快照并导出 `.pickle`，拖进官方 Memory Viz 网页，一眼就能看出是哪一行代码在持续泄漏张量。

下面是一个把 **BF16 混合精度 + Gradient Checkpointing + 异步 H2D** 结合在一起的标准单卡训练循环写法：

```python
import torch
from torch.utils.checkpoint import checkpoint

scaler = torch.amp.GradScaler("cuda", enabled=False)  # BF16 无需 GradScaler；若用 FP16 改为 True

for x, y in loader:
    x = x.to(device, non_blocking=True)
    y = y.to(device, non_blocking=True)
    optimizer.zero_grad(set_to_none=True)

    with torch.amp.autocast("cuda", dtype=torch.bfloat16):
        # 对每个 Transformer Block 启用选择性重算（use_reentrant=False 为 PyTorch 2.x 推荐写法）
        h = x
        for block in model.blocks:
            h = checkpoint(block, h, use_reentrant=False)
        loss = loss_fn(model.head(h), y)

    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()
```

<!--lab:infra-memory-->

### 6.3 算子融合与 `torch.compile` 排障

逐元素操作（如 `x = x + bias; x = gelu(x); x = dropout(x)`）如果拆成 3 个独立 Kernel 执行，每个 Kernel 都要把大张量从 HBM 读进来、算完再写回 HBM，产生 **6 次 HBM 读写** 和 3 次 Kernel 启动开销。

**算子融合（Operator Fusion）**把这三个操作合成一个 Kernel：数据从 HBM 读一次到寄存器，连续做完加偏置、GELU、Dropout，最后只写回 HBM 一次（**2 次 HBM 读写**）。在 PyTorch 2.x 中，最省事的融合入口就是 `model = torch.compile(model)`，它通过 TorchDynamo 抓计算图、TorchInductor 生成融合后的 Triton Kernel。

> **`torch.compile` 常见提速不明显的元凶——Graph Break（图断裂）**：如果模型 `forward()` 里夹杂了 `print(x.item())`、第三方纯 Python 逻辑或依赖张量值的数据流分支，TorchDynamo 只能把整张图切成十几段碎图，每段之间退回 Python 解释器执行，融合收益大打折扣。排查时只需加上环境变量 `TORCH_LOGS="graph_breaks"` 或测试时传 `torch.compile(model, fullgraph=True)`，就能立刻定位每一处打断编译的代码行。

<!--lab:infra-fusion-->

### 6.4 用 PyTorch Profiler 定位瓶颈

优化前先抓 3~5 步 Trace，拖进 `chrome://tracing` 或 Perfetto 看时间轴：

```python
import torch
from torch.profiler import profile, ProfilerActivity, schedule

with profile(
    activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA],
    schedule=schedule(wait=2, warmup=2, active=3, repeat=1),
    record_shapes=True,
    profile_memory=True,
) as prof:
    for step, (x, y) in enumerate(loader):
        if step >= 7:
            break
        train_step(x, y)
        prof.step()

print(prof.key_averages().table(sort_by="cuda_time_total", row_limit=15))
```

**怎么读 Profiler 打印出来的表格（看懂这 4 行就能抓出 80% 的慢因）**：

```text
---------------------------------  ------------  ------------  ------------  ------------  ------------
Name                                   Self CPU    Self CPU %     Self CUDA   Self CUDA %    # of Calls
---------------------------------  ------------  ------------  ------------  ------------  ------------
aten::mm                                1.24 ms         1.4%       42.80 ms         68.5%           192
aten::_flash_attention_forward          0.85 ms         0.9%       14.20 ms         22.7%            32
aten::item                             51.40 ms        58.1%        0.00 ms          0.0%            64  <-- 隐蔽同步元凶！
cudaStreamSynchronize                  18.30 ms        20.7%        0.00 ms          0.0%            12  <-- 强行打断异步流！
---------------------------------  ------------  ------------  ------------  ------------  ------------
```

判读逻辑非常直接：
- 健康状态应该是 `aten::mm` / `cutlass_gemm` / `flash_attention` 占掉 80%+ 的 `Self CUDA %`，而 `Self CPU` 远小于 `Self CUDA`（说明 CPU 提前把活派完了，GPU 一直在连轴转）；
- 一旦看到 `aten::item`、`aten::to`（未开 `non_blocking=True`）或 `cudaStreamSynchronize` 霸占了 `Self CPU %` 榜首，说明训练主循环里有人在每步强行把标量拷回 CPU 打印或记日志，直接把异步流水线砸出了大坑。

### 6.5 单卡优化标准顺序（避坑清单）

1. **先建正确基线**：固定随机种子，确认 loss 正常收敛。
2. **Profile 找最大头**：看 GPU 时间轴有没有大段空白（CPU/DataLoader 瓶颈）还是全是碎小 Kernel（启动/同步瓶颈）。
3. **开混合精度 + 高效算子**：BF16（或 FP16+GradScaler）、FlashAttention / `F.scaled_dot_product_attention`。
4. **消掉隐蔽同步**：去掉训练循环里每步的 `loss.item()`、`print(tensor)`、频繁 `torch.cuda.empty_cache()`。
5. **调大有效 Batch**：尽量吃满 GPU，显存不够时优先开 Gradient Checkpointing 或梯度累积；如果遇到“显存还剩好几个 GB 却报 CUDA OOM”（显存碎片），可在环境变量加 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` 启用可扩展显存段。
6. **开 `torch.compile`**：收益立竿见影，最后实在有热点再考虑手写 Triton / CUDA Kernel。

---

## 7. 分布式系统基本概念

从单卡走向多卡、多机时，程序从“单进程顺序执行”变成“多进程协同计算”。在写第一行分布式代码前，必须先把角色编号、启动握手、五大集合通信和死锁原因彻底搞清。

### 7.1 Rank、World Size、Process Group 与建连握手

- **World Size**：参与本次分布式训练的总进程数（例如 4 机 × 8 卡 = 32）。
- **Rank**：当前进程在全局的唯一编号（`0` 到 `World Size - 1`）。通常只在 `Rank 0` 打日志、写评估指标和上传制品，避免 32 个进程同时写同一个文件造成冲突。
- **Local Rank**：当前进程在本机内的编号（`0` 到 `7`），用于绑定本机 GPU（`torch.cuda.set_device(local_rank)`）。
- **Process Group（通信组）**：并不是所有通信都要全集群一起参与。3D 并行中，同一台机器的 8 张卡组成一个 TP 组，不同机器相同卡号的卡组成 DP 组，各自独立通信。

**进程启动时的 `MASTER_ADDR` / `MASTER_PORT` 握手是怎么完成的？**
很多人以为 `MASTER_ADDR` 是用来传梯度的中心节点，其实不是！`MASTER_ADDR:MASTER_PORT` 上跑的只是 PyTorch 的 **TCPStore**（一个轻量的键值协调服务，默认跑在 Rank 0 上）：
1. 所有 Rank 启动后先连到 `MASTER_ADDR:MASTER_PORT`，报上自己的 `RANK` 和本机网卡地址，等待 `WORLD_SIZE` 个进程全部签到齐（Rendezvous）；
2. Rank 0 生成一个 **NCCL Unique ID** 写进 TCPStore，其余 Rank 读出该 ID；
3. 各 Rank 根据 Unique ID 建立点对点/环形的 **NVLink / IB / RoCE 直连通道**；
4. 建连完成后，后续的梯度、参数和激活同步全部直接走 NCCL 高速通道，**不再经过 `MASTER_ADDR` 的控制面 TCP**。

如果集群防火墙封了 `MASTER_PORT` 或者 `NCCL_SOCKET_IFNAME` 选了不通的内网口，就会在 `init_process_group()` 阶段直接卡死超时。

### 7.2 五大 Collective Communication（4-Rank 张量逐格推演）

光看文字定义很容易把 `Reduce-Scatter`、`All-Gather` 和 `All-to-All` 搞混。假设我们有 **4 张卡（Rank 0~3）**，每张卡初始各持有一个长度 4 的向量：
- Rank 0：`[a0, a1, a2, a3]`
- Rank 1：`[b0, b1, b2, b3]`
- Rank 2：`[c0, c1, c2, c3]`
- Rank 3：`[d0, d1, d2, d3]`

把这 4 个向量分别丢进五种集合通信原语，看通信结束后每张卡手里变成了什么：

| 原语 | 通信结束后 4 张卡各自拿到的结果 | 典型应用场景 |
|---|---|---|
| **Broadcast**（从 Rank 0） | Rank 0~3 全都是 `[a0, a1, a2, a3]` | 训练启动时把 Rank 0 的初始权重广播给所有卡 |
| **All-Reduce**（求和） | Rank 0~3 全都是 `[a0+b0+c0+d0, a1+b1+c1+d1, a2+b2+c2+d2, a3+b3+c3+d3]` | DDP 梯度同步、TP 层输出合并 |
| **Reduce-Scatter**（求和并切分） | Rank 0：`[a0+b0+c0+d0]`<br>Rank 1：`[a1+b1+c1+d1]`<br>Rank 2：`[a2+b2+c2+d2]`<br>Rank 3：`[a3+b3+c3+d3]` | FSDP / ZeRO-2/3 梯度归约并直接分片，每卡只留自己负责的那 $1/4$ |
| **All-Gather**（设初始各卡只有 `[x0]`, `[x1]`, `[x2]`, `[x3]`） | Rank 0~3 全都是 `[x0, x1, x2, x3]` | FSDP / ZeRO-3 前向/反向前临时拼出完整参数 |
| **All-to-All**（矩阵转置） | Rank 0：`[a0, b0, c0, d0]`<br>Rank 1：`[a1, b1, c1, d1]`<br>Rank 2：`[a2, b2, c2, d2]`<br>Rank 3：`[a3, b3, c3, d3]` | MoE（Expert Parallel）按路由把不同 Token 发往对应专家卡；Ulysses 序列并行转置 Head |

> **一句话打通任督二脉**：看上面表格的第 3 行和第 4 行——先对 `[a0..a3]` 做一次 **Reduce-Scatter**（每卡拿到 1 块求和结果），再做一次 **All-Gather**（把 4 块拼齐发给所有人），结果和一次 **All-Reduce** 完全等价！这就是为什么第 9 章里 ZeRO-2 用 Reduce-Scatter 替代 All-Reduce 几乎**零额外通信开销**。

**亲手验证五大原语（用 `torchrun --nproc_per_node=4 demo_collectives.py` 直接跑）**：

```python
import os
import torch
import torch.distributed as dist

dist.init_process_group(backend="gloo")  # 有 4 张 GPU 时改 "nccl" 并将 tensor 放到 cuda:local_rank
rank = dist.get_rank()
world = dist.get_world_size()

# 1) All-Reduce：每张卡初始为 [rank, rank, rank, rank]，求和后全员一致
t_ar = torch.full((world,), float(rank))
dist.all_reduce(t_ar, op=dist.ReduceOp.SUM)

# 2) Reduce-Scatter：把 4 个张量按块求和并各留 1 份
inp_list = [torch.tensor([float(rank * 10 + i)]) for i in range(world)]
out_rs = torch.zeros(1)
dist.reduce_scatter(out_rs, inp_list, op=dist.ReduceOp.SUM)

# 3) All-Gather：把各卡手里的 1 份拼成完整 4 份
out_ag = [torch.zeros(1) for _ in range(world)]
dist.all_gather(out_ag, out_rs)

# 4) All-to-All：矩阵转置式个性化交换
out_a2a = [torch.zeros(1) for _ in range(world)]
dist.all_to_all(out_a2a, inp_list)

print(f"Rank {rank} | AR={t_ar.tolist()} | RS={out_rs.tolist()} | AG={[x.item() for x in out_ag]} | A2A={[x.item() for x in out_a2a]}")
dist.destroy_process_group()
```

### 7.3 同步屏障（Barrier）、木桶效应与死锁反例

同步训练要求所有卡在同一轮迭代末尾同步梯度。只要其中**任意一张卡**因为磁盘抖动、网络丢包或温度降频慢了 200 ms，其余 31 张卡都必须在通信点干等 200 ms——这就是 **Straggler（慢节点）效应**。

- 集群规模越大，遇到 Straggler 的概率越高（假设单卡每小时抖动概率 0.5%，1,024 张卡每小时几乎必现抖动）。
- 业务代码里**不要乱加 `dist.barrier()`**，集合通信本身已隐含同步语义；只在确实需要全局文件可见性（例如 Rank 0 下载并解压完数据集后，其他 Rank 再打开文件）时使用。

**真实高频坑：集合通信死锁代码反例**
集合通信要求 Process Group 里的**每一个 Rank 都必须按完全相同的顺序调用同一个通信原语**。下面这种“按本卡条件决定是否同步”的代码，跑起来几分钟内就会触发 `NCCL Watchdog Timeout`：

```python
# ❌ 错误示范：不同 Rank 的 loss 不同，有的进了 if 调 all_reduce，有的没进 → 永久死锁！
if loss.item() > 10.0:
    dist.all_reduce(grad_norm, op=dist.ReduceOp.MAX)
    print(f"Rank {rank} spike detected")

# ✅ 正确做法：所有 Rank 必须无条件一起参与通信，拿到一致的全局标志后再做分支判断
is_spike = torch.tensor([1 if loss.item() > 10.0 else 0], device=device)
dist.all_reduce(is_spike, op=dist.ReduceOp.MAX)  # 所有 Rank 都执行
if is_spike.item() > 0:
    # 现在所有 Rank 看到的条件完全一致，不会死锁
    skip_optimizer_step()
```

<!--lab:infra-barrier-->

### 7.4 容错与原子 Checkpoint

多机训练中只要有一张卡挂了，默认行为是整个作业退出，再由调度器从最近一次 Checkpoint 重启恢复。写 Checkpoint 时绝不能直接覆盖旧文件（写到一半进程崩了会得到半残文件，把唯一备份也毁了），标准做法是：**写入临时文件 → `fsync` 刷盘 → 原子 `os.replace` 替换目标文件（或写入 `_SUCCESS` 标记文件）**。

---

## 8. 分布式训练

### 8.1 Data Parallel 与 DDP 工作原理

**DDP（DistributedDataParallel）** 是最简单、最常用的多卡扩展方式：

1. **初始化**：Rank 0 把初始权重和 Buffer Broadcast 给所有卡，保证起点完全一致。
2. **数据切分**：通过 `DistributedSampler` 把一个全局 Batch 均分给 $N$ 张卡，每卡算不同的样本。
3. **前向与反向**：各卡独立跑前向和反向，算出各自的局部梯度。
4. **梯度桶与计算通信重叠**：DDP 不会傻等整张图的反向全部算完再发通信，而是把参数按反向求导的顺序装进一个个 **Bucket（默认约 25 MB，可用 `bucket_cap_mb` 调优）**；一旦某个 Bucket 里的梯度全部算完，立刻在后台流发起异步 `All-Reduce`，与前面层的反向计算**重叠执行**。
5. **参数更新**：所有卡拿到完全一致的平均梯度，各自执行 `optimizer.step()`，权重自然保持同步。

```mermaid
flowchart LR
    subgraph Compute["GPU 计算流（反向传播从后往前）"]
        B3["Backward: Layer N..N-k<br/>填满 Bucket 0"] --> B2["Backward: Layer ...<br/>填满 Bucket 1"] --> B1["Backward: Layer 1..k<br/>填满 Bucket 2"] --> OPT["Optimizer Step"]
    end
    subgraph Comm["NCCL 通信流（后台异步重叠）"]
        C0["All-Reduce Bucket 0"] --> C1["All-Reduce Bucket 1"] --> C2["All-Reduce Bucket 2"]
    end
    B3 -.->|"触发"| C0
    B2 -.->|"触发"| C1
    B1 -.->|"触发"| C2
    C2 -.->|"等待完成"| OPT
```

全局有效 Batch Size 为：
$$B_{\text{global}} = B_{\text{per\_gpu}} \times N_{\text{gpu}} \times N_{\text{grad\_accum}}$$

> **调参注意**：卡数从 1 扩到 8 而单卡 Batch 不变时，$B_{\text{global}}$ 会放大 8 倍。如果不相应调大学习率（SGD 常用线性缩放 $\text{lr} \propto B$，AdamW 常用平方根缩放 $\text{lr} \propto \sqrt{B}$）并配足 Warmup 步数，模型往往收敛变慢或泛化掉点。

**多机弹性启动命令（`torchrun`）**：从单机 4 卡扩到 4 机 32 卡时，训练代码**一行都不用改**，只需把启动命令换成带 Rendezvous 的多机参数（每台机器跑同一条命令，指定共享的 Master 地址）：

```bash
torchrun \
  --nnodes=4 \
  --nproc_per_node=8 \
  --max_restarts=3 \
  --rdzv_id=run_202607_01 \
  --rdzv_backend=c10d \
  --rdzv_endpoint=10.0.0.10:29500 \
  train_ddp.py
```

### 8.2 DDP 最小可运行骨架（含梯度累积 `no_sync`）

使用 `torchrun --nproc_per_node=4 train_ddp.py` 启动（`torchrun` 会自动注入 `RANK`、`LOCAL_RANK`、`WORLD_SIZE`、`MASTER_ADDR`、`MASTER_PORT`）：

```python
import os
from contextlib import nullcontext
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DataLoader, DistributedSampler

def main():
    dist.init_process_group(backend="nccl")
    local_rank = int(os.environ["LOCAL_RANK"])
    torch.cuda.set_device(local_rank)

    model = build_model().to(local_rank)
    model = DDP(model, device_ids=[local_rank])

    sampler = DistributedSampler(train_dataset, shuffle=True)
    loader = DataLoader(
        train_dataset, batch_size=32, sampler=sampler,
        num_workers=4, pin_memory=True, persistent_workers=True,
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-4)
    grad_accum_steps = 4

    for epoch in range(num_epochs):
        sampler.set_epoch(epoch)  # 必须调用，否则每个 epoch 洗牌顺序相同
        optimizer.zero_grad(set_to_none=True)
        for step, (x, y) in enumerate(loader):
            x = x.to(local_rank, non_blocking=True)
            y = y.to(local_rank, non_blocking=True)
            # 只在最后一个 micro-batch 才触发跨卡 All-Reduce，前几步关闭同步省通信
            is_sync_step = (step + 1) % grad_accum_steps == 0
            sync_ctx = nullcontext() if is_sync_step else model.no_sync()
            with sync_ctx:
                loss = loss_fn(model(x), y) / grad_accum_steps
                loss.backward()
            if is_sync_step:
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)

    dist.destroy_process_group()

if __name__ == "__main__":
    main()
```

### 8.3 为什么不用 `nn.DataParallel`（DP）

| 对比项 | `DataParallel` (DP) | `DistributedDataParallel` (DDP) |
|---|---|---|
| 进程模型 | 单进程多线程，受 Python GIL 限制 | 一卡一进程，无 GIL 争抢 |
| 通信方式 | 每步把参数从 GPU 0 广播出去，再把输出/梯度聚回 GPU 0 | 基于 NCCL Ring/Tree All-Reduce，负载完全均衡 |
| 显存均衡 | GPU 0 显存明显偏高（容易先 OOM） | 各卡显存基本一致 |
| 计算通信重叠 | 不支持 | 支持 Bucket 异步重叠 |
| 多机扩展 | 不支持 | 原生支持 |

### 8.4 扩展效率（Scaling Efficiency）与常见坑

若单卡吞吐为 $T_1$，$N$ 张卡总吞吐为 $T_N$，则扩展效率为：
$$\text{Efficiency} = \frac{T_N}{N \times T_1}$$

做扩展性测试时必须声明口径：
- **弱扩展（Weak Scaling）**：保持每卡 Batch 不变，总 Batch 随卡数线性增加（大模型预训练常用，机内 8 卡理想效率可达 90%~95%）。
- **强扩展（Strong Scaling）**：固定总 Batch 不变，增加卡数后每卡 Batch 变小；当单卡 Batch 小到吃不满 GPU 算力且通信占比飙升时，效率会迅速下降。

<!--lab:infra-ddp-->

**DDP 常见坑**：
1. 忘了调用 `sampler.set_epoch(epoch)`，导致每个 Epoch 数据顺序完全一样。
2. 梯度累积时，中间步没有用 `with model.no_sync():`，导致每个 micro-batch 都做了一次多余的 All-Reduce。
3. 验证阶段只在 Rank 0 跑且内部触发了分布式同步操作（或耗时太长超过了默认的 NCCL 10 分钟超时），导致其他 Rank 一直卡死到超时。
4. 随便开启 `DDP(..., find_unused_parameters=True)`：每一步都会遍历整张 Autograd 计算图寻找未参与反向的参数，开销很大且会破坏 Bucket 顺序；如果结构固定，应改用 `static_graph=True` 或直接清理掉模型里没用到的分支参数。
5. 验证集用 `DistributedSampler` 导致指标有微小偏差：默认情况下样本数不能被 `world_size` 整除时，`DistributedSampler` 会**复制补齐**开头几条样本，导致多卡评测结果与单卡略有出入；严谨评测时应对齐样本 ID 去重，或在验证集设置 `drop_last=False` 后按真实总样本数加权聚合。

---

## 9. 大模型并行策略

当单卡装不下模型静态状态（例如 7B 需 ~112 GB、70B 需 ~1.1 TB）或长上下文激活爆显存时，DDP 就无能为力了，必须把模型、状态或序列切分到多张卡上。

多维并行把所有 GPU 组织成一个多维逻辑网格（**Device Mesh**）。以 **2 机 × 8 卡 = 16 张卡**排成 `DP=2 × PP=2 × TP=4` 为例，为了把高频的 TP 留在机内 NVLink、把低频的 PP/DP 放到跨机，具体 Rank 通信组映射如下：

| 通信维度 | 通信组划分（Rank 编号） | 所在硬件域 | 通信内容与频率 |
|---|---|---|---|
| **TP 组**（大小 4） | `[0,1,2,3]`, `[4,5,6,7]`, `[8,9,10,11]`, `[12,13,14,15]` | 严格机内 NVLink | 每层 2 次 All-Reduce（最高频） |
| **DP 组**（大小 2） | `[0,4]`, `[1,5]`, `[2,6]`, `[3,7]`, `[8,12]` ... | 机内或跨机 IB/RoCE | 每步反向 Bucket 异步 All-Reduce |
| **PP 组**（大小 2） | `[0,8]`, `[1,9]`, `[2,10]`, ... `[7,15]` | 跨机 IB/RoCE | 仅阶段边界点对点 Send/Recv 激活 |

<!--lab:infra-mesh-->

### 9.1 ZeRO 与 FSDP：切分训练状态

DDP 的最大浪费在于每张卡都完整复制了一份一模一样的优化器状态、梯度和参数。DeepSpeed **ZeRO** 和 PyTorch **FSDP** 通过逐步分片消除冗余（假设 $N$ 张卡，每参数 16 B = 2 B 参数 + 2 B 梯度 + 12 B 优化器状态）：

| 策略 | 分片内容 | 每卡静态显存（每参数） | 通信量（相比 DDP） | 适用场景 |
|---|---|---:|---|---|
| **DDP** | 无 | $16\text{ B}$ | $1\times$（All-Reduce 梯度） | 单卡能装下全部状态 |
| **ZeRO-1** | 优化器状态 | $4 + \frac{12}{N}\text{ B}$ | $1\times$（几乎无额外通信） | 性价比最高，几乎免费省显存 |
| **ZeRO-2** | 优化器 + 梯度 | $2 + \frac{14}{N}\text{ B}$ | $1\times$（Reduce-Scatter 替代 All-Reduce） | 中等模型微调常用 |
| **ZeRO-3 / FSDP Full Shard** | 优化器 + 梯度 + 参数 | $\frac{16}{N}\text{ B}$ | $1.5\times$（前向/反向各多一次 All-Gather 参数） | 单卡放不下模型权重，配合预取掩盖通信 |

以 **7B 模型（静态 112 GB）跑在 8 张卡上**为例：
- DDP：每卡 112 GB（爆 80 GB 显存）；
- ZeRO-1：每卡 $28 + 84/8 \approx 38.5\text{ GB}$；
- ZeRO-2：每卡 $14 + 98/8 \approx 26.3\text{ GB}$；
- ZeRO-3 / FSDP：每卡 $112/8 = 14\text{ GB}$（连 24 GB 卡都有机会跑起来！）。

<!--lab:infra-zero-->

PyTorch FSDP 最小启用骨架（相比 DDP，只需用 `FSDP` 包装模型并指定按 Transformer Block 粒度自动分片）：

```python
import torch
from functools import partial
from torch.distributed.fsdp import FullyShardedDataParallel as FSDP, MixedPrecision, ShardingStrategy
from torch.distributed.fsdp.wrap import transformer_auto_wrap_policy

wrap_policy = partial(transformer_auto_wrap_policy, transformer_layer_cls={TransformerBlock})
mp_policy = MixedPrecision(param_dtype=torch.bfloat16, reduce_dtype=torch.bfloat16, buffer_dtype=torch.bfloat16)

model = FSDP(
    model,
    auto_wrap_policy=wrap_policy,
    mixed_precision=mp_policy,
    sharding_strategy=ShardingStrategy.FULL_SHARD,  # ZeRO-3；改 SHARD_GRAD_OP 即 ZeRO-2
    device_id=local_rank,
)
```

> **FSDP1 到 FSDP2（`fully_shard`）的演进**：早期 FSDP1 把一个 Block 里的所有参数强行拼成一根一维的 `FlatParameter`，和 `torch.compile`、LoRA 冻结部分参数以及张量并行混用时非常别扭。PyTorch 2.4+ 推出的 **FSDP2（`torch.distributed._composable.fsdp.fully_shard`）** 改为基于 **DTensor** 按参数自身维度（默认第 0 维）直接分片，彻底去掉了 `FlatParameter`，能与 `torch.compile`、TP（2D 并行）和 DCP 跨拓扑 Checkpoint 无缝协作，新项目推荐直接采用 FSDP2。

### 9.2 Tensor Parallelism（TP，张量并行）的矩阵分块推演

TP 把**单层内部的大矩阵乘法**切到多张卡上并行算（以 Megatron-LM 为代表）。为什么一个两层 MLP（$Y = \text{GeLU}(XA)B$）只需要在最后做 **1 次 All-Reduce**，中间完全不用通信？把矩阵按块写开就一目了然：

把第一层权重 $A$ 按**列切分**为 $[A_1, A_2]$（Column Parallel），把第二层权重 $B$ 按**行切分**为 $\begin{bmatrix} B_1 \\ B_2 \end{bmatrix}$（Row Parallel）：

$$Y = \text{GeLU}\big(X [A_1, A_2]\big) \begin{bmatrix} B_1 \\ B_2 \end{bmatrix} = \big[\text{GeLU}(X A_1),\; \text{GeLU}(X A_2)\big] \begin{bmatrix} B_1 \\ B_2 \end{bmatrix} = \underbrace{\text{GeLU}(X A_1) B_1}_{\text{GPU 0 独立算出}} + \underbrace{\text{GeLU}(X A_2) B_2}_{\text{GPU 1 独立算出}}$$

- 因为 $\text{GeLU}$ 是**逐元素激活函数**，满足 $\text{GeLU}([Z_1, Z_2]) = [\text{GeLU}(Z_1), \text{GeLU}(Z_2)]$，所以 GPU 0 和 GPU 1 算完第一层后直接各自过激活、各自乘 $B_1$ 和 $B_2$，**中间零通信**；
- 只有最后把两张卡的局部结果相加时，才需要做 **1 次 All-Reduce**。
- **Attention 层**同理：Multi-Head Attention 天然按 Head 维度切分（列并行，每卡独立算自己那几个 Head 的 $Q,K,V$ 和 Softmax），最后输出投影 $W_O$ 按行切分，算完做 **1 次 All-Reduce**。

因此每个 Transformer Block 前向总共只需 **2 次 All-Reduce**（Attention 后 1 次，MLP 后 1 次），反向对称也只需 2 次。

> **选型铁律**：TP 每层都要同步通信且卡在计算关键路径上，对带宽和延迟极其敏感，**通常只放在单机 NVLink 内部（如 TP ≤ 8）**，尽量不要跨机做 TP。

<!--lab:infra-tensor-->

### 9.3 Pipeline Parallelism（PP，流水线并行）

PP 按**层（Layer）**切分模型，例如 32 层模型分成 4 段（Stage），每张卡放 8 层。

如果一次只送整个 Batch 穿过 4 张卡，任意时刻只有 1 张卡在干活，3 张卡在空转。解法是把一个 Batch 切成 $m$ 个 **Micro-batch** 依次推进：
- **GPipe**：先把 $m$ 个 Micro-batch 的前向全部跑完，再跑反向。优点是简单，缺点是必须把 $m$ 份激活全存显存里，峰值显存高。
- **1F1B（One Forward One Backward）**：进入稳态后每张卡交替执行“1 次前向 + 1 次反向”，算完反向立刻释放对应激活，显存峰值只与流水线级数 $p$ 相关，不再随 $m$ 线性暴涨。

无论哪种调度，流水线开头和结尾都有不可避免的**气泡（Bubble）**，气泡占比近似为：
$$\text{Bubble Ratio} \approx \frac{p - 1}{m + p - 1}$$
可见当微批数 $m \gg p$（通常取 $m \ge 4p$，例如 4 级流水至少切 16 个 Micro-batch，气泡降到 $3/19 \approx 15.8\%$）时，气泡才能压到较低水平。如果想在不增大全局 Batch 的前提下进一步压气泡，Megatron-LM 还支持 **Interleaved 1F1B（虚拟流水线并行，VPP）**：每张卡不再只放连续的 1 个大段，而是交错放 $v$ 个更小的虚拟段（例如 32 层 4 卡、$v=2$ 时，GPU 0 放第 `1-4` 层和第 `17-20` 层），气泡占比可再除以 $v$（代价是点对点通信次数乘以 $v$）。PP 阶段间只传激活张量（点对点 Send/Recv），通信量比 TP 小得多，适合**跨机扩展**。

<!--lab:infra-bubble-->

### 9.4 Sequence / Context Parallelism（SP / CP：Ring Attention 与 Ulysses）

训练 32K、128K 甚至 1M 超长上下文时，即便开了 TP，LayerNorm、Dropout 和长序列 Attention 的激活仍会撑爆显存。这里有两条互补的路线：

1. **Megatron Sequence Parallel（SP）**：在 TP 组内，把非张量并行的区域（LayerNorm / Dropout）沿序列维度切分，顺便把原本 TP 的 All-Reduce 拆成 Reduce-Scatter + All-Gather，**零额外通信**省下大量激活显存。
2. **Context Parallel（CP）**：专门切分长序列的 Attention 计算，工程上最主流的是两种实现：
   - **Ring Attention**：把序列切块放到 $P$ 张卡上（每卡只存自己那 $S/P$ 段的 $Q_i, K_i, V_i$）。计算时，每张卡的 $Q_i$ 保持不动，把 $K, V$ 块沿逻辑环传给下一张卡，同时用异步通信把“传输下一块 KV”隐藏在“计算当前块 FlashAttention”后面；转完一圈就等价于算完了全局 Attention。
   - **DeepSpeed Ulysses**：进入 Attention 前，对 $Q, K, V$ 做一次 **All-to-All**，把“按序列切分、全 Head”转置成“全序列、按 Head 切分”；然后每张卡直接调本地标准 FlashAttention 算自己分到的那几个 Head；算完再做一次 All-to-All 转置回按序列切分。Ulysses 通信量小、实现干净，但并行度受限于 KV Head 数（GQA 只有 8 个 KV Head 时最多扩到 8 卡，超大上下文常与 Ring Attention 混用）。

```mermaid
flowchart LR
    subgraph Ring["Ring Attention（传 KV 块，计算与通信重叠）"]
        R0["GPU 0: 固定 Q0"] -->|"发 K0,V0"| R1["GPU 1: 固定 Q1"]
        R1 -->|"发 K1,V1"| R2["GPU 2: 固定 Q2"]
        R2 -->|"发 K2,V2"| R3["GPU 3: 固定 Q3"]
        R3 -->|"发 K3,V3"| R0
    end
    subgraph Ulysses["DeepSpeed Ulysses（All-to-All 转置切分维度）"]
        U1["[B, S/P, H, D] 按序列切"] -->|"All-to-All"| U2["[B, S, H/P, D] 按 Head 切"]
        U2 -->|"本地 FlashAttention"| U3["[B, S, H/P, D]"]
        U3 -->|"All-to-All"| U4["[B, S/P, H, D] 按序列切"]
    end
```

### 9.5 Expert Parallelism（EP）与 MoE 路由细节

MoE（Mixture of Experts，如 Mixtral、DeepSeek-V3）把传统稠密 FFN 换成多个独立的“专家 FFN”，每个 Token 经门控路由器（Router）打分后只激活其中 Top-$k$（如 Top-2）个专家，实现“**总参数量巨大、但单 Token 实际计算量很小**”。

```mermaid
flowchart LR
    T["本卡 Token 批次"] --> RT["Router (Top-k 门控打分)"]
    RT -->|"All-to-All Dispatch (按目标专家重排发送)"| E0["GPU 0: Expert 0, 1"]
    RT -->|"All-to-All Dispatch"| E1["GPU 1: Expert 2, 3"]
    E0 -->|"All-to-All Combine (加权传回原卡)"| OUT["原卡恢复 Token 顺序"]
    E1 -->|"All-to-All Combine"| OUT
```

EP 的工程核心难题在于**路由负载不均（Load Imbalance）**：
- 如果某批语料里 60% 的 Token 都被 Router 分给了 Expert 0，GPU 0 会成为全集群的 Straggler，甚至直接 OOM；
- **Capacity Factor（容量因子 $C$）与 Token Dropping**：为保证张量形状固定、不爆显存，很多训练框架给每个专家设了最大接纳上限 $\text{Capacity} = \frac{\text{Tokens} \times k}{\text{NumExperts}} \times C$（常见 $C = 1.0 \sim 1.25$）。超过容量的 Token 直接被丢弃（**Token Dropping**，走残差直连跳过该层 FFN）。$C$ 太小丢 Token 损精度，$C$ 太大补零（Padding）浪费算力；
- **负载均衡机制**：训练中通常加入**辅助负载均衡损失（Auxiliary Load Balancing Loss）**惩罚路由倾斜，或采用 DeepSeek-V3 的无辅助损失动态偏置调节（Auxiliary-Loss-Free Balancing），在不干扰主语言模型梯度的前提下把各专家负载拉平。

<!--lab:infra-expert-->

### 9.6 并行策略选型速查表

| 场景 | 首选方案 | 原因 |
|---|---|---|
| 单卡放得下，想多卡加速 | **DDP** | 最简单、通信少、扩展效率最高 |
| 7B ~ 14B，单机 8 卡微调 | **FSDP / ZeRO-2 或 ZeRO-3** + 激活重算 | 无需改模型代码即可切分显存 |
| 30B ~ 70B+，多机训练 | **机内 TP（≤8） + 机间 FSDP/DP（或 PP）** | 机内吃满 NVLink，机间压低跨节点通信 |
| 超大上下文（32K ~ 128K+） | 上述方案 + **CP（Ring Attention / Ulysses）** | 切分长序列激活与 KV |
| MoE 模型（如 Mixtral / DeepSeek） | **TP/DP + EP（Expert Parallel）** | 专家参数独立分布，靠 All-to-All 路由 |

> **工程原则**：永远先选**能装得下且最简单**的策略。每增加一维并行，通信拓扑、Checkpoint 转换和排障复杂度都会翻倍。

**实战白板推演：70B 模型在 64 张 H100（8 机 × 8 卡）上怎么配 3D 并行？**
1. **先算总静态显存**：70B × 16 B/参数 = **1,120 GB**（单张 80 GB 卡绝对装不下）。
2. **定机内维度（TP）**：每台机器有 8 张卡且带 900 GB/s NVSwitch，直接把 **`TP = 8`** 严丝合缝放进单机内部——每层权重和激活沿隐藏维切 8 份，高频 All-Reduce 全部留在 NVLink 里跑，不碰跨机网卡。
3. **定跨机维度（PP 与 DP/FSDP）**：8 台机器如果配 **`PP = 2 × DP(ZeRO-1) = 4`**（总卡数 $8 \times 2 \times 4 = 64$）：
   - 经 `TP=8 × PP=2` 切分后，单卡只存 $1/16$ 的模型参数（约 4.4B），对应权重 + 梯度 = $4.4\text{B} \times 4\text{ B} \approx \mathbf{17.5\text{ GB}}$；
   - 优化器状态再经 `DP=4` 的 ZeRO-1 分片，单卡只存 $1/64$ 的优化器状态 = $70\text{B} \times 12\text{ B} / 64 \approx \mathbf{13.1\text{ GB}}$；
   - **单卡静态显存合计仅 ~30.6 GB**，剩下接近 **50 GB** 的宽裕空间全部留给大 Micro-batch 激活值和通信缓冲区，轻松把 MFU 推到 45%~50%+！

---

## 10. 通信、NCCL 与集群网络

NCCL（NVIDIA Collective Communications Library）是 NVIDIA 提供的 GPU 集合通信底层库，PyTorch DDP/FSDP、DeepSpeed、Megatron 的通信最终都落到 NCCL 执行。

### 10.1 Ring All-Reduce 分步推演与 Tree All-Reduce

假设有 $N = 4$ 张卡（G0~G3），每张卡有一个大小为 $M$ 的梯度张量，切成 4 块（每块 $M/4$，记为 $0,1,2,3$ 号块），连成环 `G0 → G1 → G2 → G3 → G0`：

1. **Reduce-Scatter 阶段（共 $N-1 = 3$ 步）**：
   - 第 1 步：G0 把自己的块 0 发给 G1，G1 把块 1 发给 G2，G2 把块 2 发给 G3，G3 把块 3 发给 G0；收到后立刻累加到本卡对应块上。
   - 第 2 步：每张卡把刚累加好的那一块继续顺时针发给下游并累加。
   - 第 3 步：再传并累加一次。此时 **G1 手里的块 0、G2 手里的块 1、G3 手里的块 2、G0 手里的块 3** 已经各自集齐了 4 张卡的完整总和！
2. **All-Gather 阶段（共 $N-1 = 3$ 步）**：
   - 每张卡把自己手里那块“完整总和”顺时针传给下一张卡，收到后直接**覆盖**本卡旧块；连续传 3 步后，4 张卡全部拿齐 4 块完整总和。

```mermaid
flowchart LR
    G0["GPU 0<br/>终获完整块 3"] -->|"每步发 M/4"| G1["GPU 1<br/>终获完整块 0"]
    G1 -->|"每步发 M/4"| G2["GPU 2<br/>终获完整块 1"]
    G2 -->|"每步发 M/4"| G3["GPU 3<br/>终获完整块 2"]
    G3 -->|"每步发 M/4"| G0
```

把 4 张卡在每一步手里的关键累加块展开成一张状态表（设初始 4 张卡分别为 `a, b, c, d`，下标 `0..3` 表示块号，`Σ` 表示 4 卡完整和）：

| 阶段 / 步数 | GPU 0 收到并更新的块 | GPU 1 收到并更新的块 | GPU 2 收到并更新的块 | GPU 3 收到并更新的块 |
|---|---|---|---|---|
| **RS 第 1 步** | 块 3 变为 `a3+d3` | 块 0 变为 `a0+b0` | 块 1 变为 `b1+c1` | 块 2 变为 `c2+d2` |
| **RS 第 2 步** | 块 2 变为 `a2+c2+d2` | 块 3 变为 `a3+b3+d3` | 块 0 变为 `a0+b0+c0` | 块 1 变为 `b1+c1+d1` |
| **RS 第 3 步** | 块 1 变为 **`Σ1`** | 块 2 变为 **`Σ2`** | 块 3 变为 **`Σ3`** | 块 0 变为 **`Σ0`** |
| **AG 第 1~3 步** | 顺时针广播 `Σ1`，收齐 `Σ0,Σ2,Σ3` | 顺时针广播 `Σ2`，收齐 `Σ0,Σ1,Σ3` | 顺时针广播 `Σ3`，收齐 `Σ0,Σ1,Σ2` | 顺时针广播 `Σ0`，收齐 `Σ1,Σ2,Σ3` |

- **单卡总发送量**：共 $2(N-1)$ 步，每步发 $M/N$，总计：
  $$V_{\text{send}} = 2 \times \frac{N-1}{N} \times M \approx 2M$$
  它**几乎与卡数 $N$ 无关**！这就是 Ring 在大消息下能吃满链路带宽的根本原因。
- **Tree All-Reduce（延迟最优）**：Ring 的步数是 $2(N-1)$，当集群扩展到上千张卡且消息很小时，光启动延迟 $\alpha \times 2(N-1)$ 就把时间吃光了。Tree 算法把通信步数降到 $O(\log N)$，非常适合小消息和超大集群。实际中 NCCL 会按消息大小和拓扑自动在 Ring、Tree、NVLS（NVSwitch 硬件多播）之间切换。

<!--lab:infra-ring-->

### 10.2 拓扑感知：Rail-Optimized 8-GPU/8-NIC 与 NUMA 亲和

一台典型 8 卡训练服务器（如 DGX/HGX H100）的互联带宽差距极其悬殊：

| 链路层级 | 典型带宽（单向/双向） | 适合放置的通信 |
|---|---|---|
| 机内 NVLink / NVSwitch | 300 ~ 900 GB/s | **TP**、机内 All-Reduce / All-to-All |
| 机内 PCIe Gen4/Gen5 | 32 ~ 128 GB/s | 主机内存 H2D/D2H、无 NVLink 卡间通信 |
| 机间 IB / RoCE（8×400G） | 400 GB/s 聚合（50 GB/s/卡） | **DP / FSDP / PP** 跨机通信 |
| 普通万兆以太网（10/25G） | 1.25 ~ 3.1 GB/s | 仅适合控制面、监控和拉取镜像 |

为了把 8 张 400G 网卡全部跑满，大规模 AI 集群普遍采用 **Rail-Optimized（轨道优化）拓扑**与严格的 **PCIe/NUMA 亲和**：
- 机内每张 GPU 独占同一个 PCIe Switch 下的一张 RDMA 网卡（GPU 0 ↔ NIC 0，GPU 1 ↔ NIC 1……）；
- 跨机时，所有机器的 **NIC 0 都连到同一台 Leaf 交换机（Rail 0）**，所有机器的 NIC 1 都连到 Rail 1，以此类推；
- 这样跨机 DP/FSDP 同步时，Node A 的 GPU 0 和 Node B 的 GPU 0 只需经过 **1 跳 Leaf 交换机**就能直通，不必跨 Spine 交换机争抢上行带宽！

```mermaid
flowchart TB
    subgraph Spine["Spine 层（跨 Rail 互联）"]
        SP["Spine Switches"]
    end
    SP --- R0["Leaf Switch Rail 0"]
    SP --- R1["Leaf Switch Rail 1"]
    subgraph Node1["节点 1 (NUMA 0 / PCIe Switch)"]
        N1G0["GPU 0"] ---|"NVSwitch 900GB/s"| N1G1["GPU 1"]
        N1G0 ---|"同 PCIe Sw (PIX)"| N1C0["NIC 0"]
        N1G1 ---|"同 PCIe Sw (PIX)"| N1C1["NIC 1"]
    end
    subgraph Node2["节点 2 (NUMA 0 / PCIe Switch)"]
        N2G0["GPU 0"] ---|"NVSwitch 900GB/s"| N2G1["GPU 1"]
        N2G0 ---|"同 PCIe Sw (PIX)"| N2C0["NIC 0"]
        N2G1 ---|"同 PCIe Sw (PIX)"| N2C1["NIC 1"]
    end
    N1C0 --- R0
    N2C0 --- R0
    N1C1 --- R1
    N2C1 --- R1
```

在机器上跑 `nvidia-smi topo -m` 可以一眼看出每张 GPU 和每张 NIC 之间的亲和关系：`PIX`（同一个 PCIe Switch，最优）> `PXB`（跨 PCIe 桥但同 NUMA）> `NODE`（同 NUMA 跨 Host Bridge）> `SYS`（跨 CPU Socket 走 UPI/QPI，带宽暴跌且延迟高，务必避免）。

一份典型 4 卡双 NUMA 节点的 `nvidia-smi topo -m` 输出与判读方法：

```text
        GPU0    GPU1    GPU2    GPU3    NIC0    NIC1    CPU Affinity    NUMA Affinity
GPU0     X      NV18    NV18    NV18    PIX     SYS     0-31            0
GPU1    NV18     X      NV18    NV18    PIX     SYS     0-31            0
GPU2    NV18    NV18     X      NV18    SYS     PIX     32-63           1
GPU3    NV18    NV18    NV18     X      SYS     PIX     32-63           1
NIC0    PIX     PIX     SYS     SYS      X      SYS
NIC1    SYS     SYS     PIX     PIX     SYS      X
```

判读结论：
- GPU0/1 与 `NIC0` 是 **`PIX`**（挂在同一颗 PCIe Switch 下，可直通 GPUDirect RDMA），且都归属 `NUMA 0`（CPU 0-31）；
- GPU2/3 与 `NIC1` 是 **`PIX`**，归属 `NUMA 1`（CPU 32-63）；
- 如果错误地把 GPU0 绑定去用 `NIC1`（关系为 `SYS`），每次 RDMA 都要跨 CPU Socket 走 UPI 总线，实测跨机带宽可能直接腰斩！配 NCCL 时配合 `NCCL_NET_GDR_LEVEL=PIX`（或 `PHB`）并按 `NUMA` 绑核（`numactl` / K8s Topology Manager）就能稳稳吃满硬件带宽。

<!--lab:infra-fabric-->

### 10.3 `nccl-tests` 压测：`algbw` 与 `busbw` 换算及排障清单

遇到分布式训练慢或 Hang，不要盲猜业务代码，先跑 `nccl-tests` 里的 `all_reduce_perf` 测硬件通信基线。输出表里有两个核心带宽指标，很多人容易看反：

- **算法带宽（`algbw`）**：把整个张量大小 $M$ 直接除以耗时 $t$，即 $\text{algbw} = M / t$；
- **总线带宽（`busbw`）**：折算成**单卡实际跑在物理链路上的吞吐**，才能直接跟硬件标称带宽（比如 NVLink 单向 450 GB/s 或 400G IB 50 GB/s）对比！对于 $N$ 张卡的 All-Reduce（由 10.1 节知单卡实际发送量是 $2 \frac{N-1}{N} M$）：
  $$\text{busbw} = \text{algbw} \times \frac{2(N-1)}{N}$$

**心算校验**：8 卡机内跑 1 GB 张量 All-Reduce，耗时 `5.0 ms`：
- $\text{algbw} = 1\text{ GB} / 0.005\text{ s} = 200\text{ GB/s}$；
- $\text{busbw} = 200 \times \frac{2 \times 7}{8} = 200 \times 1.75 = \mathbf{350\text{ GB/s}}$（对照 H100 单向 450 GB/s NVLink，硬件通信处于健康水位；如果只有 30 GB/s，说明 NVLink 没通或走了 PCIe）。

一份健康的 8×H100 机内 `all_reduce_perf` 典型输出片段长这样（注意小包时 `busbw` 低是因为受启动延迟 $\alpha$ 支配，消息到 64 MB 以上才爬上带宽平顶）：

```text
#       size         count      type   redop    time(us)   algbw(GB/s)   busbw(GB/s)
       65536         16384     float     sum       18.40          3.56          6.23
     8388608       2097152     float     sum       72.10        116.35        203.61
    67108864      16777216     float     sum      365.40        183.66        321.40
   536870912     134217728     float     sum     2620.00        204.91        358.60
  1073741824     268435456     float     sum     5180.00        207.29        362.75
```

**常用 NCCL 调优与诊断环境变量速查**：
- `NCCL_IB_HCA=mlx5_0,mlx5_1,...`：显式指定高速 IB/RoCE 网卡列表，防止混入低速管理网卡；
- `NCCL_IB_QPS_PER_CONNECTION=4`：增大每条 RDMA 连接的 Queue Pair 数量，多路径 ECMP 环境下常能明显提升跨机带宽；
- `NCCL_ALGO=Ring` / `Tree`：排查算法选择异常时临时固定算法（默认自动切换即可，勿盲目写死）；
- `NCCL_P2P_DISABLE=1` / `NCCL_IB_DISABLE=1`：排障二分法利器——关掉 P2P 或 IB 后如果不 Hang 了，立刻就能锁定是 PCIe/NVLink 还是 RDMA 网络故障。

**NCCL Hang / 超时排障四步法**：
1. **看全量 Rank 日志，别只看 Rank 0**：Rank 0 报 `NCCL Watchdog Timeout` 往往只是受害者，真正凶手是 Rank 5 早就 OOM 或抛 Python 异常退出了。
2. **查 Collective 调用顺序不一致**：检查是否有条件分支导致部分 Rank 少调或多调了一次集合通信（见 7.3 节反例）。
3. **打开诊断环境变量**：
   ```bash
   export NCCL_DEBUG=INFO
   export NCCL_DEBUG_SUBSYS=INIT,NET
   export TORCH_DISTRIBUTED_DEBUG=DETAIL
   export TORCH_NCCL_ASYNC_ERROR_HANDLING=1
   ```
   重点确认日志里出现了 `NET/IB` 或 `GDRDMA`，而不是静默回退到了慢速 `NET/Socket`，并检查 `NCCL_SOCKET_IFNAME` 和 `NCCL_IB_HCA` 是否选对了高速网卡。
4. **跑 `nccl-tests` 隔离问题**：先双机跑 `all_reduce_perf -b 8M -e 1G -f 2 -g 8`，如果基准带宽就异常，直接找网络/集群运维查光模块、PFC/ECN 和驱动。

---

## 11. 数据流水线与存储

在大规模训练中，“数据喂不饱 GPU”是最常见也最隐蔽的算力浪费。很多团队花了几百万买卡，结果因为读数据链路没设计好，卡常年跑在 40% 利用率上。

### 11.1 数据生命周期与可追溯性

```mermaid
flowchart LR
    A["原始语料 / 图片"] --> B["校验与清洗"]
    B --> C["去重与过滤"]
    C --> D["切分 / Tokenize"]
    D --> E["打包为 Shard"]
    E --> F["版本化快照"]
    F --> G["多机流式训练读取"]
```

生产数据集必须固化**元数据清单（Manifest）**：数据来源、时间范围、过滤规则、Tokenizer 版本、样本总数、文件列表和 SHA256 校验和。否则模型效果突然掉点，或者遇到合规删数请求（如“把某来源的语料从训练集彻底移除”）时，根本无从查起。

### 11.2 小文件问题、Sharding 与五大主流格式对比

对象存储和分布式文件系统对“1,000 万个 50 KB 的小文件”极其不友好：元数据查询、建连和随机 I/O 会吃光吞吐（见 4.2 节算账）。标准解法是**打包成连续大文件（Shard）**，按业务形态选对应格式：

| 格式 | 存储布局 | 随机访问 | 核心优势 | 典型适用场景 |
|---|---|---|---|---|
| **Parquet** | 列式存储 + 压缩（Snappy/Zstd）+ RowGroup | 差（按列块读） | 极高压缩比、列裁剪、Spark/DuckDB 生态最全 | 原始语料清洗、表格/特征数仓、离线 ETL |
| **Arrow (IPC/Feather)** | 内存列式零拷贝布局 | 良（可 mmap） | 零反序列化直接进内存，跨 Python/C++/Rust 共享 | 中间预处理缓存、HuggingFace Datasets 底层 |
| **mmap `.bin/.idx`** | 连续二进制 Token 数组 + 偏移量索引文件 | **极佳**（$O(1)$ 查索引） | 操作系统按页懒加载，极低 CPU 开销，确定性切片 | LLM 预训练（Megatron-LM 标准格式） |
| **WebDataset (`.tar`)** | 顺序 POSIX tar 归档（同前缀为一组样本） | 差（纯顺序流读） | 天然适配对象存储顺序流，零随机寻道，多模态友好 | 大规模图文/音视频流式训练（CLIP/Diffusion） |
| **Lance / MosaicML MDS** | 现代列式/分片格式 + 内置随机索引与版本控制 | **极佳**（支持快速随机读与向量索引） | 兼具高压缩、多模态二进制块、快速随机抽样与断点续读 | 多模态大模型训练、向量检索与数据湖一体 |

> **Shard 大小的权衡**：Shard 太小（几 MB），对象存储请求数过多、元数据开销大；Shard 太大（几十 GB），如果分片总数小于总 Worker 数（例如只有 4 个 Shard 却开了 8 个并发读取进程），部分 Worker 会直接无活可干，且打乱粒度和断点恢复变粗糙。工程上通常把单 Shard 控制在 **100 MB ~ 1 GB**，并保证 Shard 总数是总读取 Worker 数的数倍。

<!--lab:infra-shards-->

### 11.3 Streaming（流式读取）、分层 Shuffle 与确定性断点续训

当数据集达到几十 TB、本地磁盘装不下时，必须从对象存储边下边训（Streaming）。全量全局 Shuffle 代价太高，工程上普遍采用**两级 Shuffle**：
1. **Shard 级打乱**：每个 Epoch 根据 `(seed, epoch)` 确定性打乱所有 Shard 的读取顺序，并按 Rank 互不重叠地分配 Shard。
2. **Buffer 级打乱**：每个 Worker 维护一个有限大小的内存缓冲区（Shuffle Buffer，如 10,000 条），读满后随机弹出样本。

> **常见坑**：如果原始数据是按类别连续排列的（比如先 10 万张猫、再 10 万张狗），而 Shuffle Buffer 只有几百条，局部打乱根本混不开相邻同类样本，会导致训练梯度剧烈震荡。务必在**离线打包 Shard 时先做一次全局打散**，再在训练时做两级 Shuffle。

**流式训练挂了重启，如何做到“确定性断点续训（Deterministic Resume）”？**
如果重启后 DataLoader 又从第 0 条数据重新读起，模型会重复吃一遍刚训过的语料，导致 Loss 曲线出现假性骤降（过拟合），或者漏掉后半段数据。工程上的标准解法（如 PyTorch `StatefulDataLoader` / MosaicML Streaming）：
- 在每个 Checkpoint 里，除了模型和优化器状态，额外保存每个 Rank 的**数据游标状态**：`(epoch, shard_id, sample_offset, worker_rng_state)`；
- 恢复时直接按 `(epoch, seed)` 重建相同的 Shard 排列，用索引文件或 HTTP Range 请求把读取指针直接 `seek` 到 `shard_id` 的 `sample_offset` 处，实现毫秒级无缝续训。

下面是用 **WebDataset** 从对象存储流式读取 `.tar` 分片并配合两级 Shuffle 的最小骨架（同时把多条短文本做 **Sequence Packing** 拼接成固定长度 4096，避免 Padding 浪费 30%~50% 的有效算力）：

```python
import webdataset as wds
from torch.utils.data import DataLoader

# 对象存储上的 1000 个 256MB 分片：shard-0000.tar ~ shard-0999.tar
urls = "pipe:aws s3 cp s3://ml-data/shards/shard-{0000..0999}.tar -"

dataset = (
    wds.WebDataset(urls, resampled=False, shardshuffle=1000)  # 1) Shard 级打乱
    .shuffle(10_000)                                           # 2) Buffer 级打乱
    .decode("pil")                                             # 或对文本做 json 解码
    .to_tuple("jpg", "cls")
)

loader = DataLoader(dataset, batch_size=64, num_workers=4, pin_memory=True, prefetch_factor=2)
```

> **LLM 预训练必做优化——Sequence Packing（序列打包）**：如果语料里 70% 的文档只有 500 个 Token，而上下文窗口设为 4096，直接按条补 `<pad>` 会白白浪费一大半计算量。标准做法是把多条短文档用 `<eos>` 首尾拼接塞满一条 4096 序列，并把每条文档的边界偏移 `cu_seqlens` 传给 **FlashAttention `varlen` 接口**，通过块对角注意力掩码防止不同文档之间互相偷看（Cross-Document Leakage），有效 Token 吞吐常能直接提升 1.5x~2.5x。

<!--lab:infra-shuffle-->

### 11.4 数据质量监控与 Feature Store 的 Point-in-Time Join

- **训练数据质量红线**：监控空文本率、长度分布（超长截断/Padding 占比）、重复率、损坏文件率、Tokenizer 未知词比例。很多莫名其妙的 Loss Spike 或 `NaN` 追到最后都是某条脏数据（例如混进了未转义的特殊控制符或全空样本）导致的。

在大规模训练启动前，花 2 分钟对新分片跑一次 **Pre-Flight 数据体检脚本**，往往能提前拦下烧掉几万块算力的脏数据事故：

```python
import hashlib
import json
from pathlib import Path

def preflight_check_jsonl(path: str, max_len: int = 8192) -> None:
    total, empty, over_len, dup = 0, 0, 0, 0
    seen = set()
    with Path(path).open("r", encoding="utf-8") as f:
        for line in f:
            total += 1
            text = json.loads(line).get("text", "").strip()
            if not text:
                empty += 1
                continue
            if len(text) > max_len * 4:  # 粗估超长字符
                over_len += 1
            digest = hashlib.md5(text.encode("utf-8")).hexdigest()
            if digest in seen:
                dup += 1
            seen.add(digest)
    print(f"Total={total} | Empty={empty/total:.2%} | OverLen={over_len/total:.2%} | ExactDup={dup/total:.2%}")
    assert empty / max(total, 1) < 0.005, "空样本比例超标，禁止启动训练！"
```
- **Feature Store 的适用边界与 Point-in-Time Join**：在推荐、风控、广告等传统结构化 ML 中，Feature Store 至关重要——它统一离线训练和在线推理的特征计算，并通过 **Point-in-Time Join（时间点关联）** 防止把“未来信息”泄漏进历史训练样本（避免线上效果暴跌的训练-服务偏差）。

看一个具体例子就能懂什么是 **Point-in-Time Join**：假设你在训练反欺诈模型，有一笔交易事件发生在 `10:05`，而用户的“近 1 小时交易次数”特征表在 `10:00` 和 `10:10` 各落了一次快照：

| 交易事件表（Label） | 特征快照表（`user_1h_tx_cnt`） | 错误的普通 `JOIN` 结果 | 正确的 Point-in-Time Join |
|---|---|---|---|
| `user=U1`, `event_time=10:05`, `is_fraud=1` | `10:00` → `cnt=2`<br>`10:10` → `cnt=9`（已包含 10:05 后的暴增） | 取了 `10:10` 或最新值 `cnt=9`（**未来数据穿越泄漏！** 离线 AUC 0.99，上线直接崩） | 严格取 `feature_time <= event_time` 且最近的一条：`10:00` 的 `cnt=2` |

而大语言模型预训练/微调主要面向非结构化语料和 Prompt，通常直接用版本化语料流水线即可，不必强行套传统 Feature Store。

---

## 12. 实验追踪、模型注册与 MLOps

没有工程化管理的训练很快就会演变成“对象存储里堆着 `model_v3_final_really_final.pt`，没人知道它是用哪份数据、哪个 Commit、哪版 Tokenizer 训出来的”。

### 12.1 可复现实验与数据血缘（Lineage）缓存失效

一次可复现的训练 Run 必须自动记录六要素：
1. **代码**：Git Commit Hash + 是否有未提交的 Dirty Diff；
2. **数据**：数据集版本 ID / Manifest Hash + 切分方式；
3. **配置**：完整超参数、并行拓扑、随机种子；
4. **环境**：容器镜像 Digest（如 `@sha256:9f86...`，绝不要只写 `:latest`）、PyTorch/CUDA 版本；
5. **过程指标**：Loss、学习率、吞吐（tokens/s）、验证集指标曲线；
6. **产物（Artifacts）**：Checkpoint 路径、Tokenizer、离线评测报告。

把“原始数据 → 清洗去重 → 分词打包 → 多卡训练 → 离线评测”连成有向无环图（**血缘图**），每一步的缓存键由 `(输入数据 Hash + 脚本代码 Hash + 参数 Hash)` 共同决定。举个具体例子：
- 如果今天只是**换了新版 Tokenizer 词表**（`tokenize` 节点参数变了），而原始语料和清洗脚本没动：血缘系统会自动判定 `clean_dedup` 节点**缓存命中（直接跳过，省下几小时 Spark 集群费用）**，而 `tokenize → train → eval` 三个下游节点**全部失效重跑**；
- 如果只是改了学习率，连 `tokenize` 都能直接复用缓存，只重跑 `train → eval`。

```mermaid
flowchart LR
    RAW["原始语料<br/>hash: a1b2 (命中)"] --> CLEAN["清洗去重<br/>hash: c3d4 (命中跳过)"]
    CLEAN --> TOK["分词打包<br/>Tokenizer 变更 (失效重跑)"]
    TOK --> TRN["多卡训练<br/>上游变更 (失效重跑)"]
    TRN --> EVL["离线评测<br/>上游变更 (失效重跑)"]
```

<!--lab:infra-lineage-->

### 12.2 模型注册表（Model Registry）：S3 指针 + 校验和模式

“把 `.pt` 传到 S3”不等于模型注册，但**反过来也千万别把 140 GB 的大模型权重直接上传塞进 MLflow Server 或关系数据库里**——那样不仅会把追踪服务内存和磁盘打爆，还会拖垮并发下载。

生产环境的标准做法是 **S3 指针 + 内容校验和（Pointer + Checksum）模式**：
- 权重文件（推荐 `safetensors` 分片）由训练节点直接并行写入对象存储的不可变路径（如 `s3://ml-artifacts/models/qwen-ft/run_8421/`）；
- Model Registry 里只存轻量元数据：对象存储 URI 列表、每个分片的 `SHA256` 校验和、来源 `run_id`、代码 Commit、数据 Manifest 版本、Tokenizer 哈希、输入输出 Schema、离线评测分数；
- 生命周期用**别名（Alias）**管理（如 `@staging`、`@champion`、`@challenger`、`@archived`），上线部署器只认 Registry 里的版本和别名，拉取权重后必须先校验 `SHA256` 才允许加载提供服务。

一份生产级 **Model Registry 元数据清单（`model_card.json`）** 示例——轻巧、可审计、自带回滚所需的全部信息：

```json
{
  "model_name": "qwen-8b-sft",
  "version": "v2026.07.14-r42",
  "alias": "champion",
  "source_run_id": "mlflow-run-8421",
  "git_commit": "7c91e4a9d2",
  "dataset_manifest": "s3://ml-data/shards/v202607/manifest.json#sha256:ab12cd",
  "tokenizer_sha256": "5e884898da28047151d0e56f8dc62927",
  "weights_uri": "s3://ml-artifacts/models/qwen-8b-sft/run-042/",
  "files": [
    {"name": "model-00001-of-00002.safetensors", "sha256": "e3b0c442..."},
    {"name": "model-00002-of-00002.safetensors", "sha256": "9f86d081..."}
  ],
  "eval_metrics": {"golden_f1": 0.934, "json_valid_rate": 0.996, "safety_refusal": 0.992}
}
```

### 12.3 训练流水线编排（Argo Workflows DAG）与 MLflow 示例

生产训练流水线通常由 **Argo Workflows / Kubeflow Pipelines / Airflow** 按 DAG 编排：

```mermaid
flowchart LR
    A["数据校验"] --> B["预处理 / 分片"]
    B --> C["多卡训练"]
    C --> D["离线评测门禁"]
    D --> E["模型注册"]
    E --> F["灰度发布"]
```

流水线节点必须满足**幂等性**（任务失败重试不会重复注册两个版本或覆盖线上最优模型），且节点间只传对象存储路径/元数据。下面是一个最小可落地的 **Argo Workflows DAG YAML**，把“分片 → 训练 → 评测注册”串起来（通过轻量参数传递 S3 路径）：

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Workflow
metadata:
  generateName: llm-finetune-pipeline-
spec:
  entrypoint: train-and-eval-dag
  templates:
    - name: train-and-eval-dag
      dag:
        tasks:
          - name: shard-data
            template: run-step
            arguments:
              parameters: [{name: cmd, value: "python prep_shards.py --out s3://ml/shards/v202607"}]
          - name: train-model
            dependencies: [shard-data]
            template: run-step
            arguments:
              parameters: [{name: cmd, value: "torchrun --nproc_per_node=8 train.py --data s3://ml/shards/v202607 --ckpt s3://ml/ckpt/run42"}]
          - name: eval-and-register
            dependencies: [train-model]
            template: run-step
            arguments:
              parameters: [{name: cmd, value: "python eval_gate.py --ckpt s3://ml/ckpt/run42 --min-f1 0.92 --register-alias staging"}]
    - name: run-step
      inputs:
        parameters: [{name: cmd}]
      container:
        image: registry.example.com/ai/trainer@sha256:9f86d081884c7d659a2feaa0c55ad015
        command: ["sh", "-c", "{{inputs.parameters.cmd}}"]
```

配合在训练与评测脚本中用 MLflow 记录元数据和对象存储指针（而非重复拷贝大权重）：

```python
import mlflow

mlflow.set_tracking_uri("http://mlflow.internal:5000")
mlflow.set_experiment("ticket-classifier-v2")

with mlflow.start_run(run_name="lr1e-4-bs64"):
    mlflow.log_params({
        "lr": 1e-4, "batch_size": 64,
        "dataset_ver": "s3://ml/shards/v202607#sha256:ab12cd",
        "git_commit": "7c91e4a",
    })
    for epoch in range(num_epochs):
        train_loss, val_f1 = train_and_eval(epoch)
        mlflow.log_metrics({"train_loss": train_loss, "val_f1": val_f1}, step=epoch)
    mlflow.log_artifact("eval_report.json")
    mlflow.set_tag("weights_uri", "s3://ml/ckpt/run42/model.safetensors")
    mlflow.set_tag("weights_sha256", "e3b0c44298fc1c149afbf4c8996fb924")
```

### 12.4 MLOps 自动化晋级门禁（CI/CD for Models）

代码发布有单测和集成测试，模型发布同样不能靠算法同学在群里发一句“我觉得效果不错，推上线吧”。成熟的模型 CI/CD 至少包含五道自动化门禁：

| 门禁阶段 | 自动化检查内容 | 不通过时的动作 |
|---|---|---|
| **1. 代码与配置 PR** | 单测、Tokenizer/Schema 兼容性检查、50 步小样本冒烟训练（确认不 OOM 且 Loss 下降） | 阻断合入 |
| **2. 离线质量门禁** | 冻结黄金测试集分数、分组公平性、JSON 格式合规率、安全拒答率不得低于 `@champion` | 禁止注册 `@staging` |
| **3. 推理性能门禁** | 目标 GPU 上自动跑 `vllm bench serve`，校验 TTFT/TPOT P95 与显存水位不退化 | 禁止进入灰度 |
| **4. 影子流量（Shadow）** | 复制线上真实流量异步打给新模型，对比延迟、报错率与输出分布差异（不影响用户） | 发现隐蔽脏输入兼容性问题 |
| **5. 灰度统计门禁** | 按 `version=canary` 分桶跑满最低样本量，通过双比例 Z 检验 / Mann-Whitney 检验后放量 | 自动 `rollout undo` 回滚 |

---

## 13. 模型推理基础

训练追求的是“在可接受时间内吞掉尽量多样本”，而在线推理要同时守住三个相互拉扯的指标：**低延迟（用户体验）、高吞吐（单卡性价比）、高可用（稳态与突发不雪崩）**。

### 13.1 延迟、吞吐、利特尔法则与 P99 排队爆炸

- **Latency（延迟）**：单个请求从发出到拿到完整结果的耗时，可拆为 `网络耗时 + Queue Time（排队） + Service Time（实际计算）`。
- **P50 / P95 / P99**：中位数与尾延迟。平均值极易掩盖长尾抖动——99% 的用户很快，但 1% 的请求卡了 5 秒，在 1,000 QPS 下每分钟就有 600 个用户超时。
- **利特尔法则（Little's Law）**：在稳态系统中，系统内平均并发请求数 $L$ 等于平均到达率 $\lambda$ 乘以平均停留时间 $W$：
  $$L = \lambda \cdot W$$
  举个例子：如果单副本服务吞吐 $\lambda = 20\text{ req/s}$，平均端到端耗时 $W = 0.5\text{ s}$，系统内平均在途请求就是 $L = 10$ 条。一旦流量突增到 25 req/s 超过服务上限，队列会线性增长，$W$ 随之飙升。

**为什么不能把在线推理 GPU 打到 95% 利用率？**
排队论（以最经典的 M/M/1 队列为例）给出了残酷的非线性规律：设服务利用率 $\rho = \lambda / \mu$（到达率 / 处理能力），平均排队等待时间为：
$$W_q = \frac{\rho}{1 - \rho} \cdot \frac{1}{\mu}$$
假设单次推理计算耗时 $1/\mu = 20\text{ ms}$，看利用率从 50% 爬升到 98% 时排队时间怎么爆炸：

| 利用率 $\rho$ | 因子 $\rho / (1-\rho)$ | 平均排队耗时 $W_q$ | 平均总耗时 $W$ | 工程感受 |
|---:|---:|---:|---:|---|
| 50% | 1.0 | 20 ms | 40 ms | 丝滑，抗突发余量足 |
| 70% | 2.33 | 47 ms | 67 ms | **在线服务常见安全水位** |
| 80% | 4.0 | 80 ms | 100 ms | 轻微毛刺，P99 开始抬头 |
| 90% | 9.0 | 180 ms | 200 ms | 延迟翻倍，随时可能触发告警 |
| 95% | 19.0 | 380 ms | 400 ms | **P99 彻底爆炸**，轻微抖动即雪崩 |
| 98% | 49.0 | 980 ms | 1,000 ms | 几乎全员超时重试，触发级联雪崩 |

这就是为什么容量规划里永远要留 **25%~30% 的安全余量**，绝不能拿离线压测的 100% 满载 QPS 当在线服务容量。

### 13.2 三种推理模式对比

| 模式 | 核心指标 | 典型架构 | 典型场景 |
|---|---|---|---|
| **在线推理（Online）** | P95/P99 延迟、可用性 | 常驻 GPU 服务 + 负载均衡 + 弹性扩缩 | 搜索排序、实时风控、对话助手 |
| **批量推理（Batch）** | 总耗时、单样本成本 | 大 Batch 离线作业 + Spot 实例 | 每日全量用户画像、离线语料打标 |
| **流式推理（Streaming）** | 端到端低延迟、状态维护 | 消息队列（Kafka）+ 有状态流计算 | 实时语音转写、视频流监控、日志异常检测 |

### 13.3 动态批处理（Dynamic Batching）的权衡

单条请求送进 GPU 往往严重吃不满算力（Memory-bound）。Serving 框架（如 Triton）会引入**动态批处理**：设置两个参数——`max_batch_size` 和 `max_queue_delay_ms`。

- 只要凑够 `max_batch_size` 立刻送 GPU；
- 没凑够但队首请求等待时间达到 `max_queue_delay_ms`，也立刻发车，防止低流量时无限傻等。

> **核心权衡**：增大等待窗口和最大批量能提高吞吐、摊薄每次 Kernel 启动和读权重的固定开销，但会**直接增加队首请求的排队延迟**。在文本/变长输入场景，如果把短样本和超长样本硬拼成静态 Batch，短样本必须补大量 Padding 陪跑，造成算力浪费，通常需要按长度分桶（Bucketing）或使用第 14 章的连续批处理。

<!--lab:infra-batch-->

### 13.4 图优化、算子融合与 CUDA Graph 约束

通用推理加速离不开三板斧：

1. **推理模式必开**：`model.eval()` + `with torch.inference_mode():`（比 `no_grad()` 更彻底，关闭视图追踪和版本计数）。
2. **ONNX Runtime / TensorRT 图优化与算子融合**：
   - **常量折叠（Constant Folding）**：把推理时不变的子图提前算成常量；
   - **`Conv + BatchNorm + ReLU` 融合**：推理阶段 BN 的均值方差是固定的，可以直接把 BN 的缩放和平移参数**数学折叠进卷积权重和偏置里**，省掉整个 BN 层读写，再把 ReLU 融进卷积写回阶段；
   - **`MatMul + Add(Bias) + GeLU` 融合**：在 Transformer 里把线性层加偏置和激活融成一个 cuBLASLt/TensorRT Kernel，减少 2 次大张量 HBM 读写；
   - **针对目标卡自动调优（Auto-Tuning）**：TensorRT 构建 Engine 时会在目标 GPU 上实测几十种 Tiling 方案，挑出最快的那一个（因此 TensorRT Engine 通常绑定具体 GPU 架构与驱动版本，不可跨代直接拷贝）。
3. **CUDA Graph 消除小 Kernel 启动开销**：
   - 小 Batch 推理时，模型有几百个碎小算子，CPU 逐个发射 CUDA Kernel 的开销（每次 5~10 $\mu$s）可能比 GPU 实际算的时间还长；
   - **CUDA Graph** 在预热时把整段 GPU Kernel 序列“录制”成一张静态执行图，推理时 CPU 只需发 **1 次** `cudaGraphLaunch` 就能整图回放；
   - **为什么 CUDA Graph 要求严格静态？** 因为它录制的是固定的硬件指令流与固定显存指针地址，所以必须满足三个约束：① **输入/输出 Tensor 的 Shape 必须固定**（变长模型通常按常见 Batch Size 如 `1, 2, 4, 8, 16, 32` 预录多张 Graph，运行时向上对齐选择）；② **显存地址必须固定**（新请求数据要 `copy_()` 进预分配的静态输入 Buffer，不能新 `malloc`）；③ **图中严禁出现 CPU-GPU 同步或依赖张量数值的动态 Python 控制流**（如 `if tensor.sum() > 0:`）。

下面是一段可直接运行的 **PyTorch CUDA Graph 录制与回放模板**（注意推理时必须用 `static_input.copy_(new_x)` 往固定地址里拷贝数据）：

```python
import torch

model = build_model().cuda().eval()
static_input = torch.randn(16, 512, device="cuda", dtype=torch.float16)

# 1) 预热（完成 cuBLAS/cuDNN 工作区初始化，绝不能在录制期间做首次分配）
s = torch.cuda.Stream()
s.wait_stream(torch.cuda.current_stream())
with torch.cuda.stream(s), torch.inference_mode():
    for _ in range(3):
        static_output = model(static_input)
torch.cuda.current_stream().wait_stream(s)

# 2) 录制整段执行图
g = torch.cuda.CUDAGraph()
with torch.cuda.graph(g), torch.inference_mode():
    static_output = model(static_input)

# 3) 线上推理：拷贝到固定地址 → 1 次 replay 回放全图
def infer(new_batch: torch.Tensor) -> torch.Tensor:
    static_input.copy_(new_batch)  # 必须原地拷贝，保持显存指针不变
    g.replay()
    return static_output.clone()
```

4. **ONNX → TensorRT 离线编译与压测命令链**：
   对于 CV、推荐或固定结构的小模型，导出 ONNX 后用 `trtexec` 编译为 TensorRT Engine 并压测纯推理耗时是最直接的基准线：
   ```bash
   # 编译 FP16 TensorRT Engine（支持动态 Batch 1~32）并压测 P99
   trtexec --onnx=classifier.onnx \
     --saveEngine=classifier_fp16.plan \
     --fp16 \
     --minShapes=input:1x3x224x224 \
     --optShapes=input:16x3x224x224 \
     --maxShapes=input:32x3x224x224 \
     --warmUp=2000 --iterations=500
   ```
5. **压测避坑——开放到达流（Open-Loop）vs 闭环压测（Closed-Loop）**：
   很多新手用 `for` 循环或固定 16 个同步线程发压测（上一条返回了才发下一条），这是**闭环压测**——一旦服务端变慢，压测端也自动跟着慢下来，排队积压被完全藏住了（称为 **Coordinated Omission**）。生产容量压测必须使用**开放到达流（Open-Loop）**，按固定泊松到达率（如 `vllm bench serve --request-rate 15`）不管前面有没有返回都准时发请求，这样才能测出真实的排队 P99 拐点。

---

## 14. 大语言模型推理

LLM 是自回归生成模型（一次只吐一个 Token，再把新 Token 拼回输入预测下一个），它的计算特征和传统 CV/分类模型完全不同。

### 14.1 Prefill 与 Decode：截然不同的两个阶段

一次 LLM 生成请求严格分为两个阶段：

| 维度 | **Prefill（首字填充）** | **Decode（逐词解码）** |
|---|---|---|
| 做什么 | 并行处理完整输入 Prompt，算出第 1 个输出 Token 并填充 KV Cache | 每次只输入 1 个新 Token，读取全部权重和历史 KV Cache，吐出下 1 个 Token |
| 计算特征 | 矩阵 × 矩阵（GEMM），算术强度高 | 矩阵 × 向量（小 batch 时 GEMV），算术强度极低 |
| 性能瓶颈 | **Compute-bound（算力受限）** | **Memory-bandwidth-bound（显存带宽受限）** |
| 核心体验指标 | **TTFT**（Time To First Token，首字延迟） | **TPOT**（Time Per Output Token，吐字间隔） |

用一个简单的 Roofline 直觉就能看懂为什么 Decode 慢：一个 7B BF16 模型权重占 **14 GB**。单请求 Decode 每吐 1 个 Token，都要把这 14 GB 权重从 HBM 完整读一遍。如果显卡 HBM 带宽是 2 TB/s，光读权重的物理下限就是 $14\text{ GB} / 2000\text{ GB/s} = 7\text{ ms/token}$（理论最高约 140 token/s），此时算力单元绝大部分时间都在等显存搬数据。

<!--lab:infra-phases-->

### 14.2 KV Cache 原理与显存精确计算

自回归生成第 $t$ 个 Token 时，只需要当前 Token 的 Query 去和历史所有 Token 的 Key、Value 做注意力。如果不缓存历史 $K, V$，每生成 1 个词都要重算前面所有词的线性投影，总计算量变成 $O(S^2)$。**KV Cache** 把每层算过的 $K, V$ 留在显存里，后续只算增量。

单请求或多并发下的 KV Cache 显存公式（面试高频手算题）：
$$\text{KV Cache Bytes} = 2 \times L \times n_{\text{kv}} \times d_h \times S \times B \times \text{bytes}$$
其中：
- $2$：Key 和 Value 两份；
- $L$：Transformer 层数；
- $n_{\text{kv}}$：KV Head 数（**GQA / MQA** 通过让多个 Query Head 共享同一组 KV Head，直接按比例砍掉 KV Cache！）；
- $d_h$：每个 Head 的维度（常见 128）；
- $S$：序列总长度（输入 + 输出）；
- $B$：并发序列数；
- $\text{bytes}$：精度字节数（BF16/FP16 为 2，FP8/INT8 为 1）。

**整数心算示例**：假设一个 7B/8B 级别的 GQA 模型，$L = 32$ 层，$n_{\text{kv}} = 8$（相比 MHA 的 32 直接省 4 倍），$d_h = 128$，BF16（2 字节）：
- 单 Token KV Cache $= 2 \times 32 \times 8 \times 128 \times 2 = 131{,}072\text{ B} = \mathbf{128\text{ KB/token}}$。
- 一条 4,096 长度的请求需要 $4096 \times 128\text{ KB} = \mathbf{512\text{ MB}}$。
- 若一张 40 GB 卡放完 14 GB 权重后剩 ~20 GB 给 KV Cache，最多就能并发约 **40 条** 4K 长度的请求；如果上下文拉到 32K，单条就要 4 GB，并发直接跌到 5 条！

> **从 MHA → GQA → MLA（Multi-head Latent Attention）的 KV 压缩演进**：
> 早期 LLaMA-1 用 MHA（$n_{\text{kv}} = 32$），KV Cache 极大；LLaMA-3 / Qwen2 用 **GQA**（$n_{\text{kv}} = 8$），KV 直接砍到 $1/4$；DeepSeek-V2/V3 进一步提出 **MLA**——把高维的 $K, V$ 联合低秩投影压缩成一个很短的潜在向量 $c_{\text{KV}}$（例如 512 维）存进 KV Cache，推理时通过矩阵吸收技巧把解压投影直接合并到 $W_Q$ 和 $W_O$ 里，在保持甚至超越 MHA 精度的前提下，把 KV Cache 显存再压缩 **90% 以上**，彻底释放了长上下文并发空间。

<!--lab:infra-kv-->

把公式写成 10 行 Python，面试或做容量评估时随时改参数就能算出单卡最大并发：

```python
def kv_cache_gb(layers, n_kv_heads, head_dim, seq_len, batch, dtype_bytes=2):
    total_bytes = 2 * layers * n_kv_heads * head_dim * seq_len * batch * dtype_bytes
    return total_bytes / (1024 ** 3)

# 8B GQA 模型（32 层, 8 KV heads, head_dim=128, BF16）
for seq_len in (2048, 4096, 16384, 32768):
    per_req = kv_cache_gb(32, 8, 128, seq_len, batch=1)
    max_conc = int(20.0 // per_req)  # 假设单卡留 20 GiB 给 KV Cache
    print(f"seq={seq_len:5d} | 单条 KV={per_req:.2f} GiB | 20 GiB 最大并发≈{max_conc}")
```

### 14.3 PagedAttention：像操作系统分页一样管显存

早期推理框架为每条请求按 `max_seq_len` 一次性预留一大块连续显存，导致严重浪费：
- **内部碎片**：请求实际只生成了 200 字，却占着 4,096 字的坑位；
- **外部碎片**：不同长度请求进进出出，显存碎成不连续的小空洞，总量够却分配不出连续大块。

vLLM 提出的 **PagedAttention** 借鉴了操作系统的虚拟内存分页：
- 把 KV Cache 切成固定大小的物理块（**Block / Page**，例如每块存 16 个 Token）；
- 每条请求维护一张 **Block Table**，把逻辑连续的 Token 映射到物理上任意不连续的显存块，**用一块分配一块**，显存浪费降到最后一块的页尾（通常 < 4%）；
- **Prefix Caching（前缀缓存 / RadixAttention）**：多条请求共享相同的 System Prompt 或文档上下文时，它们的 Block Table 直接指向同一批物理 KV 块，**零拷贝复用 Prefill 计算结果**，大幅降低 TTFT。

```mermaid
flowchart LR
    subgraph ReqA["请求 A（共享系统提示词 + 问题 1）"]
        A0["逻辑块 0: SysPrompt"]
        A1["逻辑块 1: 问题 1"]
    end
    subgraph ReqB["请求 B（共享系统提示词 + 问题 2）"]
        B0["逻辑块 0: SysPrompt"]
        B1["逻辑块 1: 问题 2"]
    end
    subgraph HBM["GPU HBM 物理 KV 块池（非连续按需分配）"]
        P7["物理块 #7 (RefCount=2, 共享)"]
        P2["物理块 #2 (RefCount=1)"]
        P9["物理块 #9 (RefCount=1)"]
    end
    A0 --> P7
    B0 --> P7
    A1 --> P2
    B1 --> P9
```

<!--lab:infra-pages-->

### 14.4 Continuous Batching（连续批处理）与 Chunked Prefill

- **静态批处理痛点**：一个 Batch 里有 4 条请求，3 条生成 50 字就结束了，但必须干等第 4 条生成完 1,000 字才能整体释放，大量算力和显存白白空转。
- **Continuous Batching（Iteration-Level Scheduling）**：调度粒度从“请求级”细化到“**每生成一个 Token（Iteration）级**”。只要某条请求吐出 EOS 结束，立刻移出并释放它的 KV Block，下一个迭代立刻把排队中的新请求补进来。
- **Chunked Prefill（分块预填充）**：如果一条 16K 的长 Prompt 突然进来做 Prefill，会把正在 Decode 的所有在线请求卡住几百毫秒（TTFT/TPOT 尖刺）。把长 Prefill 切成小块（如每次 512 Token），和正在 Decode 的 Token 混在同一个批次里跑，既能吃满算力又能稳住吐字延迟。

<!--lab:infra-continuous-->

### 14.5 Speculative Decoding（推测解码）

既然 Decode 阶段读一次大权重只算 1 个 Token 很浪费，能不能**读一次权重同时验证多个 Token**？
- 用一个极小的草稿模型（Draft Model）或 MTP（Multi-Token Prediction）头快速连续猜出 $k$ 个候选 Token（如 $k=4$）；
- 目标大模型在**一次前向**里并行校验这 $k$ 个候选（类似一次短 Prefill，几乎不增加额外耗时）；
- 按无损拒绝采样规则接受前面连续猜对的部分，从第一个猜错的位置用大模型分布修正，**数学上严格保证输出分布与原大模型完全一致**。
- **适用边界**：在代码补全、摘要、低温度确定性任务上接受率高，加速明显（1.5x ~ 2.5x）；但在高并发大 Batch（已经变成 Compute-bound）或高熵创意写作场景，验证开销可能抵消收益。

**推测解码的定量加速公式（一眼算出划不划算）**：
假设草稿模型每猜 1 个 Token 耗时 $t_d$，连猜 $k$ 个耗时 $k \cdot t_d$；目标大模型并行验证这 $k$ 个 Token 耗时 $t_v$（在 Memory-bound 小并发下，$t_v$ 几乎等于目标模型单步 Decode 耗时 $t_t$）；单步平均接受率为 $\alpha \in (0, 1)$。每轮期望产出的有效 Token 数（含大模型额外修正出的 1 个 Token）为：
$$\mathbb{E}[\tau] = \frac{1 - \alpha^{k+1}}{1 - \alpha}$$
带一组真实数字验证：设 70B 目标模型单步 $t_t = t_v = 15\text{ ms}$，1B 草稿模型 $t_d = 1.2\text{ ms}$，连猜 $k = 4$ 个，在代码补全场景接受率 $\alpha = 0.8$：
- 每轮期望产出 $\mathbb{E}[\tau] = (1 - 0.8^5) / (1 - 0.8) \approx \mathbf{3.36\text{ tokens}}$；
- 每轮总耗时 $= 4 \times 1.2 + 15 = \mathbf{19.8\text{ ms}}$，折合每个 Token 仅 **$5.89\text{ ms}$**；
- 相比原版 $15\text{ ms/token}$，实打实拿到 **$2.55\times$ 无损加速**！但如果高熵写作时接受率跌到 $\alpha = 0.3$，每轮只产出 $1.42$ 个 Token 却花了 $19.8\text{ ms}$（$13.9\text{ ms/token}$），几乎白忙活。

<!--lab:infra-draft-->

### 14.6 LLM 量化：W8A8、W4A16 与 KV 量化

| 方案 | 含义 | 主要收益 | 代表方法 / 注意事项 |
|---|---|---|---|
| **W4A16 / W8A16**（仅权重量化） | 权重存 INT4/INT8，计算前反量化回 FP16/BF16 | 权重体积缩 2~4 倍，**极大利好小并发 Memory-bound Decode** | AWQ、GPTQ；高并发计算密集时反量化开销可能拖慢速度 |
| **W8A8（FP8 / INT8）** | 权重和激活都量化，直接走硬件 INT8/FP8 Tensor Core | 兼顾显存压缩与**真算力翻倍**（利好 Prefill 与高并发） | SmoothQuant、Hopper/Blackwell 原生 FP8 |
| **KV Cache 量化（FP8/INT8）** | 把缓存的 $K, V$ 压成 8 bit | KV 显存直接减半，最大并发和长上下文容量翻倍 | 需实测长上下文大海捞针（NIAH）精度退化 |

### 14.7 分布式推理与 PD 分离

- **单机放得下**：优先单卡 + 多副本（DP），吞吐扩展最线性、零通信开销。
- **单卡放不下**：优先节点内 **TP**（走 NVLink，降低单请求延迟）；只有在吞吐极高或跨机时才考虑 PP 或多机推理。
- **PD 分离（Prefill-Decode Disaggregation）**：Prefill 吃算力、Decode 吃带宽，混部互相干扰。大规模集群常把一部分节点专做 Prefill、一部分专做 Decode，Prefill 算完后通过 RDMA/NVLink 把 KV Cache 传给 Decode 节点继续吐字，各自独立按 SLA 扩缩容。
  - **带宽前提**：按 14.2 节算出的 8B 模型 4K Prompt 约 512 MB KV Cache 来算，如果走 400G IB/RoCE（50 GB/s），传输仅需约 **10 ms**（完全划算）；但如果只有普通万兆以太网（1.25 GB/s），光传 KV 就要 **410 ms**，反而比本地重算更慢。所以 PD 分离通常要求高速 RDMA 网络支撑（如 Mooncake / NIXL 传输层）。

```mermaid
flowchart LR
    U["用户请求"] --> R["智能路由"]
    R --> P["Prefill 集群 (高算力型, 专注 TTFT)"]
    P -->|"RDMA / NVLink 直传 KV Cache"| D["Decode 集群 (高带宽/大显存型, 专注 TPOT)"]
    P -->|"首 Token 立即返回"| U
    D -->|"流式 SSE 吐出后续 Token"| U
```

### 14.8 实战：用 vLLM 快速拉起 OpenAI 兼容服务

```bash
# 启动 8B 模型推理服务（开启前缀缓存、分块预填充与显存占比控制）
vllm serve meta-llama/Llama-3.1-8B-Instruct \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.90 \
  --max-model-len 8192 \
  --enable-prefix-caching \
  --enable-chunked-prefill \
  --port 8000
```

服务拉起后，直接用标准 OpenAI SDK 测流式首字延迟（TTFT）与总耗时：

```python
import time
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="EMPTY")
t0 = time.perf_counter()
ttft = None
stream = client.chat.completions.create(
    model="meta-llama/Llama-3.1-8B-Instruct",
    messages=[{"role": "user", "content": "用三句话解释 PagedAttention。"}],
    max_tokens=128,
    stream=True,
)
for chunk in stream:
    delta = chunk.choices[0].delta.content
    if delta and ttft is None:
        ttft = time.perf_counter() - t0
print(f"TTFT={ttft*1000:.1f} ms | E2E={(time.perf_counter()-t0)*1000:.1f} ms")
```

---

## 15. 推理服务架构

把一个模型引擎（如 vLLM）封装成生产可用的高并发线上服务，核心是做好**分层解耦、缓存亲和路由、背压限流、智能扩缩容和多模型治理**。

```mermaid
flowchart LR
    C["Client"] --> GW["API Gateway (鉴权 / 限流 / 路由)"]
    GW --> SCH["Router / Scheduler (队列 / 缓存亲和路由)"]
    SCH --> W1["GPU Worker 1 (vLLM / Triton)"]
    SCH --> W2["GPU Worker 2 (vLLM / Triton)"]
    W1 --> OBS["Metrics / Logs / Traces"]
    W2 --> OBS
    GW --> OBS
```

### 15.1 API 网关、Prefix Cache 亲和路由与热点打散

- **API Gateway**：纯 CPU 服务，负责鉴权、租户配额（RPM/TPM）、Prompt 长度校验、审计日志、流式 SSE 转发。
  - **高频线上坑——为什么流式对话变成“卡住 15 秒然后一次性吐完”？** 90% 是因为网关层的 Nginx / Ingress 默认开启了 **`proxy_buffering on`**，把上游 vLLM 逐个吐出的 SSE Token 全攒在代理缓冲区里，等攒满 4 KB 或整个回答结束才一次性发给浏览器！配置 LLM 流式网关时务必显式关闭缓冲并拉长读超时：
    ```nginx
    location /v1/chat/completions {
        proxy_pass http://vllm_upstream;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;          # 必须关闭！否则 TTFT 实测被代理缓冲区彻底吃掉
        proxy_cache off;
        proxy_read_timeout 300s;      # 长思考/长输出场景防止 60s 默认超时断流
        chunked_transfer_encoding on;
    }
    ```
- **Router / Scheduler（缓存感知路由）**：如果网关只做普通轮询（Round-Robin），一个 10 轮多轮对话的请求会被打散到 8 台不同 Worker 上，每台都要重新 Prefill 历史上下文，**Prefix Cache 命中率直接归零**。
  - **解法**：对“前 $K$ 个 Token 的哈希（或 `session_id` / 前缀树匹配）”做**一致性哈希（Consistent Hashing）**，把共享同一前缀的请求路由到同一台 Worker，命中率常能从 <10% 拉到 70%~90%；
  - **热点倾斜（Hotspot Skew）怎么防？** 一旦某个超级热门的 System Prompt 或爆款 RAG 文档涌入 500 QPS，纯哈希会把所有流量全打死在 1 台 Worker 上，其余 7 台全闲着。生产路由（如 SGLang Router / llm-d）采用**有界负载一致性哈希（Bounded-Load Consistent Hashing）**：同时监控各 Worker 的实时排队长度与 KV Cache 水位（如 `kv_usage > 85%`），一旦首选亲和节点过载，立刻溢出到次优健康节点（甚至把极热前缀主动复制到多个节点）。

20 行 Python 看懂**带 KV 水位熔断的 Prefix Cache 亲和路由器**逻辑：

```python
import hashlib
from dataclasses import dataclass

@dataclass
class WorkerState:
    url: str
    kv_usage: float   # 0.0 ~ 1.0，来自 /metrics 实时采集
    waiting: int      # 当前排队请求数

def route_request(prefix_key: str, workers: list[WorkerState], kv_limit: float = 0.85) -> str:
    # 1) 按前缀哈希计算首选亲和节点（提高 Prefix Cache 命中率）
    idx = int(hashlib.sha256(prefix_key.encode()).hexdigest(), 16) % len(workers)
    primary = workers[idx]
    if primary.kv_usage < kv_limit and primary.waiting < 8:
        return primary.url
    # 2) 首选节点过热（热点倾斜），降级路由到当前最空闲的 Worker
    fallback = min(workers, key=lambda w: (w.kv_usage, w.waiting))
    return fallback.url
```

- **Model Worker**：只专心跑 GPU 计算与 KV Cache 管理，不掺杂业务逻辑。

### 15.2 背压（Backpressure）与过载保护

当突发流量超过集群吞吐上限时，**最致命的做法是把所有请求无限放进队列**——这会导致内存持续暴涨、排队时间拉长到几十秒，客户端早就超时重试，结果 GPU 还在拼命算一堆已经没人要的“僵尸请求”，引发雪崩。

正确的过载保护四件套：
1. **有界队列 + 快速失败**：队列满或预估等待超过阈值时，立即返回 `429 Too Many Requests` 或 `503`，保护已接纳请求的 SLO；
2. **客户端取消联动（Request Cancellation）**：客户端断开 SSE 连接时，Worker 必须立刻中止该序列的 Decode 并回收其 KV Block；
3. **分级降级**：高优先级请求插队或保底，低优先级走降级小模型；
4. **重试预算**：客户端必须带指数退避 + 抖动（Jitter）和总重试上限。

下面是一段极简但包含**有界并发背压（`429` 快速失败）+ 客户端断连自动中止下游生成**的 FastAPI SSE 网关写法：

```python
import asyncio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
MAX_INFLIGHT = 64
sem = asyncio.Semaphore(MAX_INFLIGHT)

@app.post("/v1/chat/stream")
async def chat_stream(req: Request):
    # 1) 有界并发：超过上限立即拒绝，不无限堆积队列
    if sem.locked():
        raise HTTPException(status_code=429, detail="Server busy, retry with backoff")

    async def event_gen():
        async with sem:
            async for token in upstream_vllm_stream(req):
                # 2) 客户端断开连接时立刻中止循环，通知下游释放 KV Cache
                if await req.is_disconnected():
                    break
                yield f"data: {token}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")
```

<!--lab:infra-queue-->

### 15.3 自动扩缩容与冷启动治理

GPU 推理扩容不像普通无状态微服务那样 2 秒拉起——拉取 15 GB 容器镜像、从对象存储加载几十 GB 模型权重到显存、做 CUDA Graph 预热，**整个冷启动动辄 1 ~ 5 分钟**。

- **别只看 GPU 利用率做 HPA**：等 GPU-Util 涨到 90% 再触发扩容早就晚了。更灵敏的指标是：**排队请求数 / 队列等待时间、KV Cache 使用率、运行中并发 Token 数、TTFT P95**。
- **缩短冷启动的工程手段**：
  - 保留最小热备副本兜底突发流量；
  - 权重从镜像剥离，改用本地 NVMe 缓存 / 并行文件系统 / P2P 分发（如 Dragonfly）或内存快照加速加载；
  - 按周期性业务波峰做**定时预扩容（Scheduled Scaling）**。

在 Kubernetes 上，可以用 **KEDA** 直接绑定 Prometheus 里的 vLLM 队列长度或 KV Cache 水位来驱动扩缩容（并拉长缩容冷却窗口防止抖动）：

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: vllm-autoscaler
spec:
  scaleTargetRef: {name: qwen-8b-sft}
  minReplicaCount: 2                  # 保留 2 个热备副本兜底冷启动窗口
  maxReplicaCount: 12
  cooldownPeriod: 300                 # 缩容冷静期 5 分钟，避免反复冷启动抖动
  triggers:
    - type: prometheus
      metadata:
        serverAddress: http://prometheus.monitoring:9090
        query: avg(vllm:num_requests_waiting{model_name="qwen-8b-sft"})
        threshold: "4"                # 平均排队超过 4 条请求即触发扩容
```

<!--lab:infra-autoscale-->

### 15.4 多模型服务、Multi-LoRA SGMV 与主流 Serving 栈对比

当平台要托管几十个甚至上百个微调模型时，常用三种部署形态：
- **独占 Worker**：核心大模型专用，性能隔离最好；
- **动态加载 / 卸载（Model Mesh）**：长尾低频模型按需从对象存储/主机内存换入显存，省卡但有换入冷启动；
- **多 LoRA 共置（Multi-LoRA + SGMV）**：几十个业务共用同一份 14 GB 的 Base Model 权重，每个业务只带几十 MB 的低秩适配器 $(A_i, B_i)$。前向计算拆成两路：
  1. 所有请求的隐状态 $X$ 拼成一个大 Batch，一次性过共享的 Base 权重 $XW_{\text{base}}$（吃满大矩阵 GEMM）；
  2. LoRA 分支因为不同请求对应不同的 $(A_i, B_i)$（且秩 $r$ 可能不同），如果逐条跑循环会极慢；现代推理引擎（vLLM / Punica / S-LoRA）采用 **SGMV（Segmented Gather Matrix-Vector）** 融合算子，在**单次 CUDA Kernel 启动**里按段索引把不同请求的隐藏向量分别乘以各自的 $A_i, B_i$ 再加回主干，几乎零额外开销就能在一张卡上同时服务上百个微调模型！

```mermaid
flowchart LR
    X["混合 Batch 输入 X<br/>(Req1→LoRA_A, Req2→LoRA_B, Req3→LoRA_A)"] --> BASE["共享 Base GEMM: X · W_base"]
    X --> SGMV["单次 SGMV 融合 Kernel<br/>按段分别乘 (A_i, B_i)"]
    BASE --> ADD["逐元素相加输出"]
    SGMV --> ADD
```

**上层 Serving 编排框架怎么选（Triton vs KServe vs Ray Serve）？**

| 维度 | **NVIDIA Triton** | **KServe** | **Ray Serve** |
|---|---|---|---|
| 核心定位 | 高性能 C++ 模型执行服务器 | Kubernetes 原生 Serverless/InferenceService | Python 原生分布式应用与 Pipeline 编排 |
| 多框架支持 | 极强（TRT/ONNX/PyTorch/vLLM/Python Backend） | 通过 Runtime 镜像包装任意引擎（含 vLLM/Triton） | 极强，任意 Python 逻辑直接写成 Deployment |
| 复杂编排（RAG/重排/路由） | Ensemble/BLS 支持，但写复杂业务逻辑较重 | InferenceGraph 支持有限，适合标准模型节点 | **最擅长**（纯 Python 异步调用，检索+重排+生成一把梭） |
| K8s 生态与治理 | 需自行配 HPA/Ingress/灰度 | **原生集成**（Knative 缩容到 0、Canary 流量切分、模型存储初始化器） | 通过 KubeRay Operator 跑在 K8s 上，独立路由与扩缩 |
| 推荐组合 | CV/语音/推荐模型直接上 Triton | 标准化模型托管平台：**KServe + vLLM/Triton** | 复杂多阶段 Agent/RAG 服务：**Ray Serve + vLLM** |

> 记住：**vLLM / SGLang / TensorRT-LLM 是底层推理引擎，Triton / KServe / Ray Serve 是上层服务框架**，它们在生产中通常分层搭配，而不是非此即彼。

---

## 16. Docker、Kubernetes 与 GPU 调度

### 16.1 GPU 容器与镜像最佳实践

容器用 Linux Namespace 做视图隔离、cgroup 做资源配额，**共享宿主机内核**。GPU 容器要跑起来，宿主机需要安装 **NVIDIA Driver + NVIDIA Container Toolkit**，由运行时把宿主机驱动库和 `/dev/nvidia*` 设备节点挂载进容器。

生产镜像规范：
- 固定基础镜像（带精确 CUDA/cuDNN 版本号与 Digest）和 Python 依赖锁文件；
- 多阶段构建瘦身，**不要把几十 GB 模型权重打进镜像**（改由 PVC / 对象存储挂载）；
- 非 Root 运行，严禁把 AK/SK 等 Secret 写死在 Dockerfile 中；
- 扫描漏洞、生成 SBOM 并启用镜像签名。

一份符合生产安全与缓存复用规范的 GPU `Dockerfile` 模板：

```dockerfile
# 固定基础镜像版本与 Digest，避免上游变更导致不可复现
FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04@sha256:9f86d081884c7d659a2feaa0c55ad015

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# 先只拷贝依赖锁文件，充分利用 Docker Layer 缓存
COPY requirements.lock .
RUN apt-get update && apt-get install -y --no-install-recommends python3.11 python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.lock

# 切换为非 Root 用户运行，严禁把模型权重或 AK/SK 打包进镜像
RUN useradd -m -u 10001 aiuser
COPY --chown=aiuser:aiuser src/ /app/src/
USER aiuser

ENTRYPOINT ["python3.11", "/app/src/train.py"]
```

### 16.2 Kubernetes 核心对象与 GPU Device Plugin

K8s 本身不认识 GPU，而是通过 **NVIDIA GPU Device Plugin**（以 DaemonSet 跑在每个 GPU 节点上）向 Kubelet 上报扩展资源 `nvidia.com/gpu`。

Pod 申请 GPU 的标准写法（注意 GPU 是不可压缩资源，通常在 `limits` 指定且必须是整数，K8s 会自动令 `requests == limits`）：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: llm-worker
spec:
  restartPolicy: OnFailure
  containers:
    - name: worker
      image: registry.example.com/ai/vllm:0.6.4-cu124
      resources:
        requests:
          cpu: "8"
          memory: "32Gi"
          nvidia.com/gpu: 2
        limits:
          cpu: "8"
          memory: "32Gi"
          nvidia.com/gpu: 2
      volumeMounts:
        - name: dshm
          mountPath: /dev/shm
  volumes:
    - name: dshm
      emptyDir:
        medium: Memory
        sizeLimit: 16Gi   # 避免 PyTorch DataLoader / NCCL 因 /dev/shm 64MB 默认值崩溃
```

### 16.3 Gang Scheduling（成组调度）、VolcanoJob YAML 与碎片治理

默认 K8s Scheduler 是**逐 Pod 调度**的，这对分布式训练是灾难：
- 假设集群还剩 6 张空卡，同时来了任务 A（要 4 卡）和任务 B（要 4 卡）；
- 默认调度器可能给 A 分了 3 卡、给 B 分了 3 卡，结果两家都缺 1 卡谁也启动不了，**死锁并白白占着 6 张昂贵的 GPU**！

解法是引入面向 AI 批处理的调度器（**Volcano / Kueue / YuniKorn** 或传统 HPC 集群的 **Slurm**），提供：
- **Gang Scheduling（All-or-Nothing）**：通过 `minAvailable` 声明“要么一次性把全部 Worker Pod 同时调度成功，要么一个都不占”；
- **队列、优先级与抢占（Preemption）**：高优在线推理或核心训练可抢占低优离线实验（触发 `SIGTERM` 保存 Checkpoint）；
- **Bin Packing（装箱）与拓扑感知**：尽量把小任务紧凑塞进同一台机器，给需要 8 卡整机的大任务留出完整空闲节点，同时优先把多卡任务调度到具备 NVLink / 同交换机域的节点上。

下面是一个标准的 **多机 `VolcanoJob` Gang Scheduling YAML**（2 机 × 8 卡，共 16 卡，必须 2 个节点同时就绪才启动）：

```yaml
apiVersion: batch.volcano.sh/v1alpha1
kind: Job
metadata:
  name: llm-70b-fsdp-train
spec:
  minAvailable: 2                  # Gang 门禁：2 个节点 Pod 必须同时调度成功
  schedulerName: volcano
  queue: training-high-prio
  policies:
    - event: PodFailed
      action: RestartJob           # 任意节点挂了整作业重启，从 Checkpoint 续训
  tasks:
    - replicas: 2
      name: worker
      template:
        spec:
          restartPolicy: Never
          terminationGracePeriodSeconds: 300
          containers:
            - name: trainer
              image: registry.example.com/ai/trainer@sha256:9f86d081...
              command: ["torchrun", "--nnodes=2", "--nproc_per_node=8", "--rdzv_backend=c10d",
                        "--rdzv_endpoint=llm-70b-fsdp-train-worker-0:29500", "train.py"]
              resources:
                limits:
                  nvidia.com/gpu: 8
                  rdma/rdma_shared_device_a: 8   # 申请 8 张 RoCE/IB RDMA 网卡
                  memory: "512Gi"
              volumeMounts:
                - name: dshm
                  mountPath: /dev/shm
          volumes:
            - name: dshm
              emptyDir: {medium: Memory, sizeLimit: 64Gi}
```

<!--lab:infra-gang-->

### 16.4 GPU 共享与隔离：MIG 硬件切分 vs MPS 故障域风险

对于小模型推理、开发机（Notebook）或测试环境，整卡独占利用率太低，可选以下四种形态：

| 方案 | 算力隔离 | 显存隔离 | 故障域隔离 | 特点与适用场景 |
|---|---|---|---|---|
| **整卡独占** | 完全隔离 | 完全隔离 | 完全隔离 | 大模型训练与核心在线推理首选 |
| **MIG（Multi-Instance GPU）** | **硬件级强隔离** | **硬件级强隔离** | **硬件级强隔离** | A100/H100 等支持，把 1 张大卡硬切成独立小卡（如 `1g.10gb`、`3g.40gb`），**多租户小模型推理首选** |
| **MPS（Multi-Process Service）** | 较弱（共享 SM 并行执行） | 较弱（可设配额） | **无（共享故障域！）** | 多进程真正并行吃满 SM，比 Time-Slicing 延迟低，适合**同信任域**多模型共置 |
| **Time-Slicing（时间片轮转）** | 弱（易互相抢占抖动） | **无**（易互相挤爆 OOM） | 弱 | 配置最简单，适合开发测试机、低频实验 |

**为什么多租户生产环境慎用 MPS、优先选 MIG？**
- **MPS 的共享故障域风险**：MPS 通过一个后台 `nvidia-cuda-mps-control` 守护进程把多个客户端的 CUDA Context 合并到同一个 GPU 上下文里并发执行。这意味着**只要其中一个租户的进程触发非法显存访问（Illegal Memory Access）或硬件 Xid 错误，同一张卡上所有共享 MPS 的其他无辜服务会被连带一起拖死或挂起**，而且显存带宽与 L2 Cache 互相抢占导致 P99 尾延迟剧烈抖动。
- **MIG 的硬件级隔离**：以 A100 80GB 为例，开启 MIG 后可以通过 `nvidia-smi mig` 把整卡在物理层面切分出独立的 SM、L2 Cache、显存控制器和 HBM 空间。切出来的每个 MIG 实例在 K8s 里直接作为独立资源（如 `nvidia.com/mig-1g.10gb: 1`）调度，一个实例崩了完全不影响同一张物理卡上的其他租户，性能也几乎零干扰。缺点是切分粒度固定，不支持动态扩缩（改切分通常需要排空该卡上的所有 Pod）。

```bash
# 在宿主机上为 GPU 0 开启 MIG，并切出 1 个 3g.40gb（大服务）+ 4 个 1g.10gb（小模型）
sudo nvidia-smi -i 0 -mig 1
sudo nvidia-smi mig -i 0 -cgi 3g.40gb,1g.10gb,1g.10gb,1g.10gb,1g.10gb -C
nvidia-smi -L   # 验证已生成 5 个独立 MIG 设备 UUID
```

在 K8s Pod 中申请一块 `1g.10gb` 切片只需改一行资源名：
```yaml
resources:
  limits:
    nvidia.com/mig-1g.10gb: 1   # 硬件隔离的 1/7 算力 + 10GB 独立显存
```

### 16.5 多租户配额与空闲借卡（Kueue `ClusterQueue` 示例）

企业内部通常有多个算法团队共用同一片 GPU 集群：如果死板地按团队硬切配额，A 团队半夜卡全闲着、B 团队却排队等不到卡；如果完全不设配额，B 团队一个大训会把 A 团队的卡全抢光。Kubernetes 官方批处理队列项目 **Kueue** 用 `Cohort`（共享池）+ `borrowingLimit` 优雅解决“**平时互借空闲卡、原主人提交高优任务时优雅抢占还卡**”：

```yaml
apiVersion: kueue.x-k8s.io/v1beta1
kind: ClusterQueue
metadata:
  name: team-nlp-queue
spec:
  cohort: company-gpu-pool         # 同 Cohort 内的团队可互相借用空闲 GPU
  resourceGroups:
    - coveredResources: ["nvidia.com/gpu"]
      flavors:
        - name: h100-80gb
          resources:
            - name: "nvidia.com/gpu"
              nominalQuota: 32     # 本团队保底配额 32 张 H100
              borrowingLimit: 32   # 集群有闲卡时最多可额外借用 32 张（共 64 张）
  preemption:
    reclaimWithinCohort: Any       # 其他团队急需收回自有保底卡时，允许优雅抢占（发 SIGTERM）
```

---

## 17. 可观测性与故障排查

没有可观测性的集群，出了故障只能靠重启碰运气。可观测性由三根支柱构成：**Metrics（聚合指标，看趋势和告警）、Logs（离散事件，看报错现场）、Traces（分布式链路，看跨服务耗时）**，工程上通常用 **Prometheus + Grafana + OpenTelemetry + DCGM Exporter** 落地。

### 17.1 AI Infra 五层核心指标体系与实时 MFU 上报

| 层次 | 关键指标 | 发现什么问题 |
|---|---|---|
| **硬件层（DCGM）** | SM 利用率、Tensor Core 活跃度、显存占用、温度、功耗、**Xid / ECC 错误**、NVLink/IB 带宽 | 硬件故障、过热降频、静默内存损坏 |
| **训练层** | Loss、Grad Norm、Step Time 拆解（Data / Forward / Backward / Comm / Save）、**MFU**、tokens/s | Loss Spike、数据饥饿、通信劣化、慢节点 |
| **推理层** | QPS、TTFT/TPOT（P50/P95/P99）、队列长度、KV Cache 使用率、Prefix Cache 命中率、被拒请求数 | 排队雪崩、长上下文挤爆缓存、冷启动抖动 |
| **系统层** | CPU、RSS 内存、`/dev/shm`、磁盘 I/O、TCP 重传、Pod 重启次数与 OOMKilled | 宿主机资源争抢、容器配置不当 |
| **业务/质量层** | 拒答率、空输出率、JSON 格式合规率、输入分布漂移、抽检准确率 | 模型静默退化、分词器错配、上游脏流量 |

**训练监控必报指标——实时 MFU 与 DCGM 硬件核心指标**：不要只看 `DCGM_FI_DEV_GPU_UTIL`（它只反映有没有 Kernel 在跑），在大盘里务必同时拉出以下四个 DCGM Exporter 原生指标：
- `DCGM_FI_PROF_PIPE_TENSOR_ACTIVE`：Tensor Core 真实活跃比例（训练/Prefill 阶段的核心算力体检表）；
- `DCGM_FI_PROF_DRAM_ACTIVE`：HBM 显存带宽真实占用率（Decode 阶段一眼看出是否跑满显存带宽）；
- `DCGM_FI_DEV_XID_ERRORS` 与 `DCGM_FI_DEV_ECC_DBE_VOL_TOTAL`：致命 Xid 与不可纠错双比特 ECC 错误计数，**>0 立即告警隔离节点**；
- `DCGM_FI_DEV_CLOCK_THROTTLE_REASONS`：是否因过热或功耗撞墙触发降频（常见 Straggler 隐蔽元凶）。

同时，训练脚本每 50~100 步应直接向 Prometheus/MLflow 上报实测 MFU：
$$\text{MFU} = \frac{\text{Step 有效模型 FLOPs}}{\text{Step 墙钟时间 } \Delta t \times N_{\text{gpu}} \times \text{单卡同精度峰值 TFLOP/s}}$$
其中稠密 Transformer 单步有效计算量可近似为 $6 \Phi \times T_{\text{step}}$（$T_{\text{step}}$ 为本步全局有效 Token 数；若含超长上下文，加上注意力 $O(S^2)$ 项，见 19.1 节推导）。只要 MFU 从 45% 掉到 28%，即便 `GPU-Util` 还是 99%，也能立刻发现出现了通信退化或慢节点。

### 17.2 SLI、SLO 与多窗口 Burn Rate 告警规则

- **SLI（指标）**：真实观测值，例如“每 5 分钟内，TTFT ≤ 800 ms 且正常完成的请求占比”。
- **SLO（目标）**：对业务承诺的底线，例如“30 天内 SLI ≥ 99.9%”。
- **错误预算（Error Budget）**：$1 - 99.9\% = 0.1\%$（30 天约 43 分钟的等效完全不可用额度）。

> **告警原则**：按“**错误预算燃烧率（Burn Rate）**”告警，而不是按“CPU > 80%”告警。**Burn Rate = 当前错误率 / SLO 允许的错误率**。如果 SLO 是 99.9%（允许错误率 `0.001`），线上当前错误率飙到 `1.44%`，燃烧率就是 **14.4×**——意味着按这个速度，**1 小时就会烧掉整月 2% 的错误预算，50 小时烧光整月额度**！

Google SRE 推荐的**多窗口 Burn Rate 告警（1h 长窗 + 5m 短窗同时满足）**既能快速响应突发事故，又能防止故障恢复后告警迟迟不消：

```yaml
# Prometheus AlertRule：30 天 99.9% SLO（错误预算 0.001），14.4x 燃烧率紧急呼机告警
- alert: LLMServingHighErrorBudgetBurn
  expr: |
    (
      sum(rate(http_requests_total{status=~"5..|429"}[1h])) / sum(rate(http_requests_total[1h])) > (14.4 * 0.001)
    )
    and
    (
      sum(rate(http_requests_total{status=~"5..|429"}[5m])) / sum(rate(http_requests_total[5m])) > (14.4 * 0.001)
    )
  for: 2m
  labels:
    severity: page
  annotations:
    summary: "推理服务错误预算正在以 >14.4x 速率燃烧（1h 与 5m 双窗确认），需立即介入！"
```

<!--lab:infra-budget-->

### 17.3 Prometheus 高基数（Label Cardinality）陷阱

Prometheus 中**每一组唯一的 `metric_name + labels` 组合都是一条独立的时间序列**，常驻内存并写入索引。

- 如果把 `user_id`、`request_id`、`prompt_hash` 或带动态 ID 的原始 URL 放进 Metrics Label，且又用了带 15 个分桶的 Histogram，序列数会瞬间从几千爆炸到几千万，直接把 Prometheus 打 OOM！
- **铁律**：Metrics Label 只放**低基数、可枚举维度**（如 `model_name`、`cluster`、`status_code`、`route_group`）；`request_id` 和 `user_id` 放到 **Logs 和 Traces** 中通过 Trace ID 关联查询。

<!--lab:infra-series-->

线上推理看板最常用的三条 PromQL 规则示例（以 vLLM 暴露的指标为例）：

```promql
# 1. 过去 5 分钟 TTFT P99（按模型分桶）
histogram_quantile(0.99, sum by (le, model_name) (rate(vllm:time_to_first_token_seconds_bucket[5m])))

# 2. 各副本 KV Cache 实时占用率（超过 0.85 预警排队风险）
avg by (pod, model_name) (vllm:gpu_cache_usage_perc)

# 3. 5 分钟错误率（用于 SLO 燃烧率告警）
sum(rate(http_requests_total{status=~"5..|429"}[5m])) / sum(rate(http_requests_total[5m]))
```

### 17.4 常见致命 NVIDIA Xid 错误表与两大排障剧本

大集群值班看 `dmesg -T | grep -i xid` 或 DCGM 告警，最常撞见以下四个关键 Xid：

| Xid 编号 | 含义 | 常见诱因 | 值班处理动作 |
|---:|---|---|---|
| **Xid 31** | GPU Memory Page Fault（MMU 缺页/非法访存） | 通常是**软件 Bug**（自定义 CUDA/Triton Kernel 越界、驱动 Bug），偶发硬件问题 | 先查业务代码与算子输入越界；若同卡多次无规律复现则隔离测卡 |
| **Xid 48** | Double Bit ECC Error（显存不可纠错双比特错误） | **硬件 HBM 物理损坏**（必须立即处理，否则静默算坏梯度） | 立即驱逐节点（`kubectl cordon/drain`）、重置 GPU 或报修换卡 |
| **Xid 79** | GPU has fallen off the bus（GPU 掉卡失联） | 供电不足、过热保护、PCIe 金手指/主板/驱动异常 | 整机隔离下线、查 BMC 电源/温度日志并冷重启或报修 |
| **Xid 95** | Uncontained ECC Error（未受控的显存 ECC 错误） | 严重硬件显存错误，错误已可能扩散影响多进程甚至内核 | 立即下线该节点、终止其上全部训练作业、执行完整硬件诊断（`dcgmi diag -r 3`） |

#### 剧本 A：分布式训练突然变慢、Loss Spike 或 Hang 住
1. **定时间点与最早异常 Rank**：拉取全量 Rank 日志，按时间戳排序，找到第一个报 OOM/异常/超时的 Rank。
2. **查硬件与网络**：看 DCGM 监控有没有某张卡报上述 `Xid` 错误、ECC 不可纠错、温度撞墙降频或 IB 端口丢包。
3. **对齐 Step Timeline**：对比各 Rank 的 `data_time`、`compute_time`、`comm_time`，找出 Straggler。
4. **最小复现隔离**：用 `nccl-tests` 验证集群通信基线，区分是集群硬件/网络问题还是训练脚本 Bug。
5. **遇到突然 Loss Spike / `NaN` 怎么排？**
   - 先看前几步的 **`grad_norm` 曲线**：如果 `grad_norm` 先暴涨到几百再炸出 `NaN`，通常是学习率过高、Warmup 太短或没加梯度裁剪（`clip_grad_norm_(1.0)`）；
   - 再查**数据脏样本**：把出事那一步各 Rank 正在消费的 `(shard_id, sample_id)` 打出来，常见元凶是某条全是乱码/重复字符的超长样本，或标签全为 `-100`（Ignore Index）导致交叉熵分母为 0 算出 `NaN`；
   - 最后查**数值精度**：FP16 没开动态 GradScaler、Softmax/LayerNorm 没在 FP32 下累加，或者某张卡出现了静默数据损坏（SDC，可用 `dcgmi diag` 复测）。

#### 剧本 B：线上 LLM 推理延迟飙升
沿请求链路拆解耗时：

```mermaid
flowchart LR
    A["Gateway"] --> B["Queue 等待"]
    B --> C["Preprocess"]
    C --> D["Prefill (TTFT)"]
    D --> E["Decode (TPOT)"]
    E --> F["网络流式返回"]
```

- **Queue 等待暴涨**：并发超过吞吐上限、扩容冷启动未就绪，或 KV Cache 打满导致新请求被阻塞。
- **TTFT 涨但 TPOT 稳**：上游突然涌入大批超长 Prompt，或 Prefix Cache 命中率骤降（检查是否不小心在 System Prompt 开头拼了每秒变化的动态时间戳！）。
- **TPOT 整体变慢**：并发 Batch 过大、某张卡降频、跨卡 TP 网络抖动，或未开 Chunked Prefill 导致长 Prefill 阻塞 Decode。

配合 **OpenTelemetry** 给每条请求注入同一个 `trace_id`，在 Jaeger/Tempo 里就能看到一张清晰的跨服务耗时瀑布图（一眼看出到底是鉴权慢、排队慢还是 Prefill 慢）：

```text
Trace 9f81c2a0 (Total E2E: 1,420 ms)
├─ gateway.auth_and_ratelimit   [   0 ms ..   12 ms]   12 ms
├─ router.prefix_cache_lookup   [  12 ms ..   18 ms]    6 ms
├─ vllm.queue_wait              [  18 ms ..  340 ms]  322 ms  <-- 排队偏高！
├─ vllm.prefill (1,200 tokens)  [ 340 ms ..  490 ms]  150 ms  (TTFT = 490 ms)
└─ vllm.decode  (30 tokens)     [ 490 ms .. 1420 ms]  930 ms  (TPOT = 31 ms/tok)
```

---

## 18. 可靠性、安全与多租户

### 18.1 Checkpoint 最优间隔公式与跨拓扑 Resharding

在大规模训练中，Checkpoint 频率是一道经典的数学权衡：
- **存得太密**：每次保存都会占用 I/O 和同步开销，拉低有效训练时间；
- **存得太疏**：一旦机器故障，自上次保存以来的几个小时算力全部白费。

**Young-Daly 最优 Checkpoint 间隔公式**：假设集群平均无故障时间是 $\text{MTBF}$，每次保存 Checkpoint 阻塞训练的时间是 $C$，那么让总浪费时间（保存开销 + 故障回滚损失）最小的最优保存间隔为：
$$T_{\text{opt}} \approx \sqrt{2 \cdot C \cdot \text{MTBF}}$$

**带数字算一笔账**：假设一个 512 卡集群的 $\text{MTBF} = 12\text{ 小时} = 720\text{ 分钟}$：
- 如果采用同步落盘，每次写 Checkpoint 阻塞 $C = 3\text{ 分钟}$，则最优保存间隔为：
  $$T_{\text{opt}} = \sqrt{2 \times 3 \times 720} = \sqrt{4320} \approx \mathbf{66\text{ 分钟}}$$
- 如果升级成**异步落盘（Async Checkpoint）**，显存拷到主机内存只阻塞 $C = 0.25\text{ 分钟}$（15 秒），后台线程慢慢刷盘，则最优间隔可缩短到 $\sqrt{2 \times 0.25 \times 720} \approx \mathbf{19\text{ 分钟}}$，单次故障回滚损失直接缩水 3.5 倍！

**跨拓扑 Resharding（从 8 卡变 16 卡续训怎么搞？）**：
早期分布式训练保存 Checkpoint 时，每个 Rank 各自写一个 `rank_0.pt ... rank_7.pt`，如果半夜 8 卡变 16 卡（或者挂了一台机临时用 6 台续训），旧的分片文件根本读不进去。现代训练普遍采用 **PyTorch Distributed Checkpoint（DCP，`torch.distributed.checkpoint`）**：
- 保存时记录每个张量的逻辑全局坐标与分片元数据（`.metadata`），各 Rank 并行写自己的分片，**绝不把 70B 参数聚到 Rank 0**；
- 恢复时无论世界规模从 8 卡变成 16 卡还是 4 卡，DCP 自动按新拓扑计算每个 Rank 该读哪几个字节区间，原地完成 **Resharding**：

```python
import torch.distributed.checkpoint as dcp
from torch.distributed.checkpoint.state_dict import get_state_dict, set_state_dict

# 保存（例如在 8 卡 FSDP 集群上并行写分片）
model_sd, optim_sd = get_state_dict(model, optimizer)
dcp.save({"model": model_sd, "optimizer": optim_sd}, checkpoint_id="/ckpt/step_5000")

# 恢复（哪怕扩容到 16 卡 FSDP，DCP 自动跨拓扑重分片加载！）
model_sd, optim_sd = get_state_dict(model, optimizer)
dcp.load({"model": model_sd, "optimizer": optim_sd}, checkpoint_id="/ckpt/step_5000")
set_state_dict(model, optimizer, model_state_dict=model_sd, optim_state_dict=optim_sd)
```

<!--lab:infra-restore-->

单机或小规模场景下，防半成品损坏的**原子 Checkpoint 写入**最小模板（先写临时文件 + `fsync`，再原子 `os.replace`）：

```python
import os
import torch

def save_checkpoint_atomic(state: dict, target_path: str) -> None:
    tmp_path = f"{target_path}.tmp.{os.getpid()}"
    with open(tmp_path, "wb") as f:
        torch.save(state, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)  # POSIX 同文件系统下原子替换
```

### 18.2 幂等性与智能重试

- **幂等**：流水线任务、模型注册、计费扣款都必须支持幂等（用 `run_id + artifact_sha256` 去重和原子状态转换），重试绝不能产生重复发布。
- **区分可重试错误**：节点抢占、临时网络抖动、对象存储 503 应该自动重试；配置写错、CUDA OOM、代码语法错、数据损坏属于**确定性失败**，盲目重试 5 次只会白烧 GPU 预算，必须快速失败告警。

### 18.3 多租户隔离与模型供应链安全

- **租户边界**：Namespace + RBAC + ResourceQuota + NetworkPolicy 限制东西向越权访问；对象存储按租户前缀配短期 STS 凭据；**最容易忽略的一点——多租户共享推理集群时，Prefix Cache / KV Cache 必须按租户隔离**，防止不同租户通过缓存命中时间差探测彼此 Prompt（侧信道泄露）。
- **权重格式安全**：PyTorch 传统的 `.pt/.bin` 基于 Python `pickle`，反序列化时可执行任意恶意代码（例如恶意权重文件里的 `__reduce__` 在 `torch.load` 瞬间就能执行 shell 命令）。生产环境应统一使用 **`safetensors`** 格式存储和加载权重（纯张量二进制 + JSON 头，零代码执行风险且支持 `mmap` 秒级加载），加载前强制校验 `SHA256`：

```python
import hashlib
from safetensors.torch import load_file

def load_verified_safetensors(path: str, expected_sha256: str, device: str = "cuda"):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest() != expected_sha256:
        raise RuntimeError(f"Weight checksum mismatch for {path}!")
    return load_file(path, device=device)
```

- **多租户 Prefix Cache 隔离键设计**：共享集群开启前缀缓存时，缓存查找键（Cache Key）绝不能只用 `hash(token_ids)`，必须把租户和模型维度拼进哈希前缀：`cache_key = sha256(tenant_id || model_version || block_token_ids)`，彻底杜绝跨租户缓存探测侧信道。
- **推理安全**：入口做内容审核、速率限制和输出长度封顶，防止超长输出攻击耗尽 GPU 资源。

### 18.4 灰度发布（Canary）与统计门禁

新模型上线不能一把切 100% 流量，通常按 `Shadow（影子流量对比，不影响用户）→ Canary（1% → 5% → 20% → 100%）` 渐进推进。

> **灰度监控两大坑**：
> 1. **大盘稀释陷阱**：如果新版本只接了 **1% 流量**，即便新版 50% 的请求都报错，全站整体错误率也只涨了 0.5%，看全站大盘均值根本发现不了！**必须按版本标签（`version=canary` vs `version=stable`）分桶单独监控**。
> 2. **样本量不足导致的误判**：刚切 1% 流量跑了 3 分钟、只收了 40 条请求就凭“Canary 错误率 2.5% vs Stable 0.5%”直接判定失败，很可能是小样本随机噪声。自动发布门禁（如 Flagger / Kayenta）应设定**最低样本量门槛**（如每组至少 1,000 条请求）并用统计检验（延迟分布用 **Mann-Whitney U 检验**，错误率用 **双比例 Z 检验**，$p < 0.01$ 且绝对降幅超过业务阈值）才触发自动回滚或放量。回滚时必须把“模型权重 + Tokenizer + Prompt 模板 + 推理参数”打包一起原子回退。

下面是一个可直接集成到发布流水线的 **Canary 错误率统计门禁**（双比例 Z 检验 + 最低样本量保护）：

```python
import math

def canary_error_gate(
    stable_err: int, stable_n: int,
    canary_err: int, canary_n: int,
    min_samples: int = 1000, z_crit: float = 2.576,  # 双尾 p < 0.01
) -> str:
    if stable_n < min_samples or canary_n < min_samples:
        return "HOLD (insufficient samples)"
    p1, p2 = stable_err / stable_n, canary_err / canary_n
    if p2 <= p1:
        return "PASS (canary <= stable)"
    p_pool = (stable_err + canary_err) / (stable_n + canary_n)
    se = math.sqrt(p_pool * (1 - p_pool) * (1 / stable_n + 1 / canary_n))
    z = (p2 - p1) / max(se, 1e-12)
    return "ROLLBACK" if z > z_crit else "PASS (not statistically worse)"
```

<!--lab:infra-canary-->

---

## 19. 成本与容量规划

AI Infra 工程师的终极竞争力之一，是能把 GPU 利用率、延迟和并发翻译成老板和财务听得懂的两个数字：**单次训练总价**和**每百万 Token 成本（\$/1M tokens）**。

### 19.1 推导 $6\Phi$ 训练算力公式与 $O(S^2)$ 注意力边界

为什么全行业估算稠密 Transformer 训练算力时都在用 **每 Token $6\Phi$ FLOPs**？其实推导只有三行：
- 一次线性层矩阵乘 $Y = XW$（输入维度 $d_{\text{in}}$，输出维度 $d_{\text{out}}$，参数量 $\phi = d_{\text{in}} \cdot d_{\text{out}}$），单个 Token 过这一层要做 $\phi$ 次乘法 + $\phi$ 次加法 = **$2\phi$ FLOPs**；
- **前向传播（Forward）**：每个参数参与一次乘加，全网合计约 **$2\Phi$ FLOPs/token**；
- **反向传播（Backward）**：每层要算两个矩阵乘——① 对输入激活求梯度 $\nabla X = \nabla Y \cdot W^\top$（$2\phi$），② 对权重求梯度 $\nabla W = X^\top \cdot \nabla Y$（$2\phi$），合计 **$4\Phi$ FLOPs/token**；
- **总计**：前向 $2\Phi$ + 反向 $4\Phi$ = **$6\Phi$ FLOPs/token**（如果开启 Gradient Checkpointing，反向时重算一遍前向，总计算量变成 **$8\Phi$ FLOPs/token**！）。

**什么时候 $6\Phi$ 公式会失真（$O(S^2)$ 注意力边界）？**
$6\Phi$ 只算了线性层，没有算 Attention 里 $QK^\top$ 和 $\text{Attn}\cdot V$ 这两步与序列长度 $S$ 呈平方关系的运算。加上注意力项后，单 Token 训练总计算量更精确地写作：
$$\text{FLOPs/token} \approx 6\Phi + 12 \cdot L \cdot d_{\text{model}} \cdot S$$
拿 7B 模型（$\Phi = 7\times 10^9$，$L=32$，$d_{\text{model}}=4096$）检验边界：
- 当 $S = 4096$ 时：线性层 $6\Phi = 42\text{ GFLOPs}$，注意力项 $12 \times 32 \times 4096 \times 4096 \approx 6.4\text{ GFLOPs}$（占比仅 13%，$6\Phi$ 近似够用）；
- 当 $S = 32768$（32K 长上下文）时：注意力项暴涨到 **51.5 GFLOPs**，已经**超过**线性层的 42 GFLOPs！此时如果还用 $6\Phi$ 算 MFU，会把真实硬件利用率严重低估一半以上。

**MFU 心算示例**：用 8 张峰值 300 TFLOP/s（集群总峰值 2,400 TFLOP/s）的卡训练 7B 模型（$S=4096$），若实测吞吐为 **20,000 tokens/s**：
$$\text{实际有效算力} \approx 6 \times 7 \times 10^9 \times 20{,}000 = 840\text{ TFLOP/s}, \qquad \text{MFU} = \frac{840}{2400} = \mathbf{35\%}$$

**一次完整的大模型训练预算估算（从 FLOPs 到账单）**：
假设要在 **64 张 H100 80GB**（单卡 BF16 峰值 **989 TFLOP/s**，云上租价 **\$3.5 / 卡·小时**）上继续预训练一个 **7B 模型**，语料总量 **$D = 100\text{B}$ Tokens**（序列长 $S = 4096$）：
1. **总计算量**：$6 \times \Phi \times D = 6 \times (7 \times 10^9) \times (10^{11}) = \mathbf{4.2 \times 10^{21}\text{ FLOPs}}$；
2. **集群理论峰值**：$64 \times 989 \times 10^{12} \approx \mathbf{6.33 \times 10^{16}\text{ FLOP/s}}$；
3. **不同 MFU 下的耗时与账单对比**（按总价 $= 64 \times \text{小时数} \times \$3.5$ 算）：

| 实测 MFU | 集群有效算力 | 训练总墙钟耗时 | 消耗 GPU-Hours | 纯算力预算（USD） |
|---:|---:|---:|---:|---:|
| **20%**（供数/通信严重拖后腿） | 12.66 PFLOP/s | **92.2 小时**（~3.8 天） | 5,900 卡时 | **\$20,650** |
| **40%**（良好优化基线） | 25.32 PFLOP/s | **46.1 小时**（~1.9 天） | 2,950 卡时 | **\$10,325** |
| **55%**（顶级 3D+FP8+编译优化） | 34.81 PFLOP/s | **33.5 小时**（~1.4 天） | 2,145 卡时 | **\$7,508** |

把 MFU 从 20% 优化到 45%~55%，哪怕只是一次 100B Token 的中等规模训练就能直接省下 **1 万多美元**；放到 10T Token 的千卡预训练里，就是数百万美元的直接成本差异。这就是 AI Infra 性能工程师的商业价值所在。

### 19.2 推理容量规划与每百万 Token 成本全流程算账

千万不要拍脑袋拍出“买 10 张卡”，标准容量与成本核算分五步，我们直接带入一组真实数字算到底：

1. **业务流量与 SLO**：某对话服务峰值 QPS = **25 req/s**，平均每次请求输入 1,000 tokens + 输出 500 tokens（平均总处理 1,500 tokens，其中输出 500 tokens），SLO 要求 **TTFT P95 ≤ 800 ms、TPOT P95 ≤ 50 ms**。
2. **目标硬件实测单副本拐点**：在单张 H100 80GB（假设云上包年包月折合 **\$3.5 / 卡·小时**）上用 `vllm bench serve` 跑真实长度分布压测，测得刚好守住 TTFT/TPOT SLO 的最大稳态吞吐为 **$Q_{\text{safe}} = 8\text{ req/s}$**（对应输出吞吐 $8 \times 500 = 4{,}000\text{ output tokens/s}$）。
3. **计算基础副本数与冗余**：
   - 峰值裸需求：$\lceil 25 / 8 \rceil = 4$ 张卡；
   - 按 70% 安全水位留突发缓冲（见 13.1 节排队论）并叠加 **$N+1$ 故障容灾**：$\lceil 25 / (8 \times 0.7) \rceil + 1 = \lceil 4.46 \rceil + 1 = \mathbf{6\text{ 张卡}}$。
4. **换算单百万 Output Token 成本（\$/1M tokens）**：
   - 单卡满载稳态（8 req/s）下，每小时产出 $4{,}000 \times 3600 = 14.4\text{M output tokens}$，理论底价 $= \$3.5 / 14.4 = \mathbf{\$0.24 / \text{1M output tokens}}$；
   - 真实线上考虑**峰谷潮汐**（假设 24 小时平均利用率仅为峰值的 45%，即单卡日均产出约 $4{,}000 \times 0.7 \times 0.45 \times 3600 \approx 4.54\text{M output tokens/小时}$），6 卡总开销下的真实生产成本为：
     $$\text{真实成本} = \frac{\$3.5}{4.54\text{M}} \approx \mathbf{\$0.77 / \text{1M output tokens}}$$
   这就是为什么**峰谷平均利用率**和**闲时潮汐混部**对推理毛利的影响往往比调 10% 的引擎速度还大！
5. **核算冷启动兜底**：确认突发增速下，30% 水位缓冲能否撑过新副本冷启动的 2~3 分钟。

**商业决策必算题：自建 vLLM 推理 vs 直接调商业 API，盈亏平衡点在哪？**
继续用上面的数字算：如果商业 API 报价是 **\$1.00 / 1M output tokens**，而我们自建 1 张 H100 80GB（包月折合 \$3.5 / 小时，单卡安全稳态吞吐 4,000 output tokens/s = 14.4M tokens/小时）：
- 自建的**固定成本**是不管有没有流量每小时都要付 \$3.5；
- 只有当单卡**24 小时日均产出**超过 $\$3.5 / \$1.00 = \mathbf{3.5\text{M output tokens/小时}}$（约 **972 output tokens/s**，也就是峰值容量的 **24%** 以上，叠加 $N+1$ 冗余后约 30%~35% 以上）时，自建才开始比直接调商业 API 更省钱（还没算运维人力成本）！
- **结论**：低频、长尾、突发波动极大的业务，直接调商业 API 或 Serverless GPU 往往更便宜；只有当**日均基线流量足够稳定、或者有严格数据不出域/定制微调合规要求**时，自建常驻 GPU 集群才具备显著的成本优势。

**硬件选型性价比心算（为什么不能只看单卡报价）**：
不同卡的算力、显存容量和显存带宽配比差异极大，选错卡会让单 Token 成本翻倍：

| GPU 型号 | 典型特征 | 最具性价比的负载 | 容易踩坑的负载 |
|---|---|---|---|
| **L40S (48 GB)** | 算力高（362 TFLOP/s）、单卡便宜，但显存带宽仅 **0.86 TB/s**、无 NVLink | CV/多模态、高 Prefill 占比、中小模型高并发、图像/视频生成 | 大模型低并发 Decode（带宽拖垮 TPOT）、多卡 TP 通信密集任务 |
| **A100 80GB SXM** | 2.0 TB/s HBM + 600 GB/s NVLink，生态最成熟 | 7B~70B 常规训练与均衡型在线推理 | 追求极致 FP8 算力（Ampere 架构无原生 FP8 Tensor Core） |
| **H100 / H200 SXM** | 原生 FP8、900 GB/s NVLink，H200 显存达 **141 GB / 4.8 TB/s** | 大规模预训练、70B~405B 长上下文高并发推理、PD 分离 | 低流量小模型常驻（吃不满算力和显存，闲置折旧极贵） |

<!--lab:infra-cost-->

### 19.3 降本优化的条件权衡（什么时候有效，什么时候反效果）

降本没有银弹，每项手段都有明确的适用前提和副作用，上线前必须算总账：

| 降本手段 | 生效前提与收益 | 常见反效果 / 触发条件 |
|---|---|---|
| **量化（FP8 / W4A16）** | 小并发 Memory-bound 场景用 W4A16、Hopper+ 高并发用原生 FP8，常降本 35%~50% | 大并发 Compute-bound 时 W4A16 反量化可能反慢；代码/数学/长上下文推理可能掉点，必须过评测集 |
| **大小模型路由（Model Routing）** | 简单意图占比 >50%（如客服寒暄、分类），路由给 7B/8B 综合省 50%~80% | 路由分类器本身增加 20~50 ms 延迟；误判把难题发给小模型会导致用户反复追问，反而拉高总 Token 消耗 |
| **Prefix Caching + 语义缓存** | 长 System Prompt、多轮对话、固定 RAG 文档，大幅砍掉重复 Prefill 算力 | 网关未做缓存亲和路由时命中率归零；动态时间戳放开头直接击穿缓存；多租户必须做租户级隔离 |
| **Spot 抢占式实例** | 离线批量推理、配了异步 Checkpoint 的中短期训练，省 60%~70% 算力费 | 高峰期频繁被回收（如每 15 分钟抢占一次）会导致疯狂重训与 Checkpoint 抖动，**有效算力反跌** |
| **潮汐混部（夜间借卡给离线任务）** | 业务有明显昼夜峰谷（夜间在线流量 < 20%），把空卡自动调度给批量打标/微调 | 必须配严格的抢占与清退 SLA（早高峰前 15 分钟强制退卡），否则早高峰扩容卡死引发线上事故 |
| **FinOps 成本归账与清理** | 按业务线/模型分摊账单，自动回收闲置 >48h 的开发机和 30 天前过期大 Checkpoint | 仅靠口头号召省卡基本无效，必须落地配额 + 闲置自动关机脚本 |

---

## 20. 常见技术栈与选型

| 层次 | 常见开源 / 主流技术 | 核心职责 |
|---|---|---|
| 深度学习框架 | PyTorch、JAX | 张量计算、自动微分、算子生态 |
| 分布式训练 | PyTorch DDP/FSDP、DeepSpeed、Megatron-LM | 数据/状态/张量/流水线/专家并行 |
| 集合通信 | NCCL、Gloo、MPI | GPU/CPU 间高速集合通信 |
| 底层算子 | CUDA、Triton、cuBLAS、FlashAttention | 高性能 GPU Kernel 编写与加速 |
| 数据处理 | Parquet、WebDataset、Lance、Ray Data、Spark | 语料清洗、分片打包与流式供数 |
| 实验与 MLOps | MLflow、Weights & Biases、Argo Workflows、Airflow | 实验追踪、血缘、DAG 编排、模型注册 |
| 推理引擎 | vLLM、SGLang、TensorRT-LLM、Triton、ONNX Runtime | 高吞吐低延迟模型执行与批处理 |
| 服务编排 | Ray Serve、KServe、Envoy/Kong | 多模型路由、网关、灰度与自动扩缩 |
| 调度与云原生 | Docker、Kubernetes、NVIDIA Device Plugin、Volcano/Kueue、Slurm | 容器化、GPU 资源分配、成组调度 |
| 可观测性 | Prometheus、Grafana、OpenTelemetry、DCGM Exporter | 指标、日志、链路追踪与告警 |

### 20.1 两大核心选型决策树

#### 训练框架怎么选（DDP / FSDP / DeepSpeed / Megatron-LM）

```mermaid
flowchart TD
    T0["开始：确定模型规模与硬件"] --> T1{"单卡显存装得下<br/>全部参数+梯度+优化器?"}
    T1 -->|"是"| DDP["PyTorch DDP<br/>最简单、零额外通信"]
    T1 -->|"否"| T2{"规模 ≤ 70B 且主要用<br/>HuggingFace 生态微调?"}
    T2 -->|"是"| T3{"需要 CPU/NVMe Offload<br/>或现成 ZeRO 生态?"}
    T3 -->|"是"| DS["DeepSpeed ZeRO-2 / ZeRO-3"]
    T3 -->|"否"| FSDP["PyTorch FSDP / FSDP2<br/>原生生态好、易集成 torch.compile"]
    T2 -->|"否（百卡千卡从头预训练 / MoE / 超长上下文）"| MEG["Megatron-LM / Megatron-Core<br/>3D 并行 TP+PP+CP+EP 压榨极限 MFU"]
```

#### 大模型推理引擎怎么选（vLLM / SGLang / TensorRT-LLM）

```mermaid
flowchart TD
    I0["开始：确定推理业务特征"] --> I1{"是否高度依赖多轮前缀复用<br/>/ Agent 树状调用 / 结构化 JSON 输出?"}
    I1 -->|"是"| SG["SGLang<br/>RadixAttention + 零开销 FSM 结构化解码"]
    I1 -->|"否"| I2{"团队有 C++/CUDA 人力且追求<br/>单卡极限延迟与 NVIDIA FP8/FP4 压榨?"}
    I2 -->|"是"| TRT["TensorRT-LLM<br/>编译期极限优化、延迟最低，但构建与升级成本高"]
    I2 -->|"否（通用部署 / 多 LoRA / 快速上新模型）"| VLLM["vLLM<br/>模型支持最快、PagedAttention/Multi-LoRA 生态最稳"]
```

### 20.2 五类典型业务的落地技术栈配方

| 业务场景 | 推荐落地技术栈 | 为什么这样配（不盲目堆组件） |
|---|---|---|
| **小团队单机 8 卡微调 8B/14B** | PyTorch FSDP2 + `torchrun` + MLflow + vLLM | 零额外调度框架负担，全原生生态，几天就能跑通闭环 |
| **中大型团队 32~128 卡 70B 续训** | Megatron-Core（或 FSDP2+TP）+ Volcano/Kueue + DCP + Prometheus/DCGM | 机内吃满 NVLink，机间压低跨机通信，配 Gang Scheduling 与跨拓扑续训 |
| **高并发 RAG / 多轮 Agent 推理** | Envoy/FastAPI 网关 + SGLang（或 vLLM+缓存路由）+ KEDA + OTel | 靠 RadixAttention/Prefix Cache 亲和路由打高命中率，按队列长度弹性扩缩 |
| **多模型 CV / 语音 / 推荐混合平台** | ONNX/TensorRT + Triton Inference Server + KServe | 统一托管异构小模型，享受动态批处理、GPU 共享（MIG）和原生 Canary 灰度 |
| **企业多租户研发共享 GPU 集群** | K8s + NVIDIA GPU Operator + Kueue（Cohort 借卡）+ MIG + Harbor 镜像签名 | 兼顾资源利用率、租户配额隔离、硬件故障域隔离与供应链安全 |

### 20.3 选型铁律

- **先定约束，再选方案**：把 SLO（尾延迟、错误率）、显存预算、团队运维能力写成硬门槛，实测淘汰不达标的候选，在达标方案里选**最简单、最便宜**的那个，而不是盲目追吞吐最高或论文最新的框架。
- **拒绝过度设计**：单机 8 卡 FSDP 能搞定的 14B 微调，别强行上 Megatron 3D 并行；普通图片分类服务用 Triton/ONNX Runtime 即可，别套 LLM 推理引擎。
- **POC 必须测全链路**：把故障恢复、监控指标接入、模型热更新和回滚演练都放进技术选型验收项。

<!--lab:infra-choose-->

---

## 21. 完整项目：从训练到推理服务

前面 20 章的知识点如果只停留在概念上，面试一追问“你们线上具体怎么跑的”就会露怯。下面把整条链路落成一个**真实可照着跑的 8B 模型微调与上线项目**（`train -> checkpoint/mlflow -> vllm serve -> k8s deploy -> bench`），同时在文末保留跨书实训 **工单 417** 做动态批处理的定量验证。

### 21.1 端到端系统架构与工程目录结构

```mermaid
flowchart TB
    OBJ["对象存储 (原始语料 / Shard / safetensors)"] --> PIPE["Argo Workflows DAG"]
    PIPE --> PRE["数据校验与 Sharding"]
    PRE --> TRAIN["K8s + Volcano 多卡 FSDP 训练"]
    TRAIN --> EXP["MLflow 实验追踪 (S3 指针 + SHA256)"]
    EXP --> EVAL["离线评测与质量门禁"]
    EVAL --> REG["Model Registry (@staging / @champion)"]
    REG --> SERVE["K8s GPU 推理集群 (vLLM)"]
    SERVE --> GW["API 网关 (鉴权 / 限流 / 灰度)"]
    SERVE --> OBS["Prometheus / DCGM / Grafana"]
    OBS --> ALERT["SLO Burn Rate 告警 / 一键回滚"]
```

一个麻雀虽小五脏俱全的工程仓库布局如下：

```text
llm-platform-demo/
├── configs/
│   └── sft_8b_fsdp.yaml           # 超参、FSDP 策略、数据 Manifest 版本
├── data/
│   └── prep_shards.py             # 清洗、去重、打包 Parquet/MDS 并写 manifest.json
├── train/
│   ├── train_fsdp.py              # torchrun + FSDP + SIGTERM 优雅退出 + DCP 异步保存 + MLflow 指针记录
│   └── eval_gate.py               # 冻结测试集评测 + 达标后注册 Model Registry 别名
├── deploy/
│   ├── vllm-deployment.yaml       # K8s GPU Deployment + /dev/shm + readinessProbe + Prometheus 注解
│   └── canary-ingress.yaml        # 按权重切分 5% 灰度流量到新版本
├── bench/
│   └── run_bench.sh               # vllm bench serve 真实分布压测与 SLO 校验脚本
└── Dockerfile                     # 固定 CUDA/PyTorch 底座，不含模型权重
```

### 21.2 端到端可运行命令链（从训练到压测验收）

下面按顺序给出每一环的核心命令与配置，你可以直接在多卡机器或 K8s 集群上按步跑通：

#### 步骤 1：数据冻结分片与多卡 FSDP 训练（带断点续训与 MLflow 记录）

```bash
# 1) 冻结数据并生成带 SHA256 的 Manifest
python data/prep_shards.py \
  --input s3://ml-data/raw/2026-07/ \
  --output s3://ml-data/shards/v202607/ \
  --shard-size-mb 256

# 2) 单机 8 卡 FSDP 启动训练（内置 SIGTERM 捕获与 DCP 异步保存，MLflow 仅记 S3 指针）
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export NCCL_DEBUG=WARN
torchrun --nproc_per_node=8 train/train_fsdp.py \
  --config configs/sft_8b_fsdp.yaml \
  --data-manifest s3://ml-data/shards/v202607/manifest.json \
  --ckpt-dir /mnt/nvme/ckpt/run-042 \
  --mlflow-uri http://mlflow.internal:5000 \
  --export-safetensors s3://ml-artifacts/models/qwen-8b-sft/run-042/
```

`train/train_fsdp.py` 的核心骨架（把前面学过的 **FSDP + SIGTERM 优雅退出 + DCP 断点保存 + MLflow 指针记录** 真正串成一段可运行代码）：

```python
import os, signal, sys, torch
import torch.distributed as dist
import torch.distributed.checkpoint as dcp
from torch.distributed.checkpoint.state_dict import get_state_dict
from torch.distributed.fsdp import FullyShardedDataParallel as FSDP

stop_flag = False
def _on_sigterm(signum, frame):
    global stop_flag
    stop_flag = True
signal.signal(signal.SIGTERM, _on_sigterm)

def main():
    dist.init_process_group("nccl")
    local_rank = int(os.environ["LOCAL_RANK"])
    torch.cuda.set_device(local_rank)
    model = FSDP(build_8b_model().to(local_rank), device_id=local_rank)
    optim = torch.optim.AdamW(model.parameters(), lr=2e-5)

    for step, batch in enumerate(build_loader()):
        loss = run_step(model, optim, batch, local_rank)
        # 定期保存或收到调度器 SIGTERM 抢占信号时，全员同步触发 DCP 分片落盘
        need_save = torch.tensor([1 if (stop_flag or (step + 1) % 500 == 0) else 0], device=local_rank)
        dist.all_reduce(need_save, op=dist.ReduceOp.MAX)
        if need_save.item() > 0:
            m_sd, o_sd = get_state_dict(model, optim)
            dcp.save({"model": m_sd, "optim": o_sd}, checkpoint_id=f"/mnt/nvme/ckpt/step_{step}")
            if stop_flag:
                break
    dist.destroy_process_group()
```

#### 步骤 2：离线门禁评测与本地 vLLM 冒烟验证

```bash
# 3) 在冻结评测集上跑门禁，通过后给 Model Registry 打上 @staging 别名（只写 URI + SHA256）
python train/eval_gate.py \
  --weights-uri s3://ml-artifacts/models/qwen-8b-sft/run-042/ \
  --eval-set s3://ml-data/eval/golden_v3.jsonl \
  --min-accuracy 0.88 \
  --register-name qwen-8b-sft \
  --alias staging

# 4) 本地拉起 vLLM 做推理冒烟（确认 Tokenizer、模板、Prefix Caching 与显存水位正常）
vllm serve /mnt/models/qwen-8b-sft-run-042 \
  --served-model-name qwen-8b-sft \
  --tensor-parallel-size 1 \
  --dtype bfloat16 \
  --gpu-memory-utilization 0.90 \
  --max-model-len 8192 \
  --enable-prefix-caching \
  --enable-chunked-prefill \
  --port 8000
```

#### 步骤 3：Kubernetes 生产部署（挂载 `/dev/shm`、只读权重卷与就绪探针）

```yaml
# deploy/vllm-deployment.yaml（精简生产模板）
apiVersion: apps/v1
kind: Deployment
metadata:
  name: qwen-8b-sft-canary
  labels: {app: qwen-8b-sft, version: canary}
spec:
  replicas: 2
  selector:
    matchLabels: {app: qwen-8b-sft, version: canary}
  template:
    metadata:
      labels: {app: qwen-8b-sft, version: canary}
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: vllm
          image: vllm/vllm-openai:v0.6.4
          args:
            - "--model=/models/qwen-8b-sft-run-042"
            - "--served-model-name=qwen-8b-sft"
            - "--gpu-memory-utilization=0.90"
            - "--enable-prefix-caching"
            - "--enable-chunked-prefill"
          ports: [{containerPort: 8000}]
          readinessProbe:
            httpGet: {path: /health, port: 8000}
            initialDelaySeconds: 45
            periodSeconds: 10
          resources:
            limits:
              nvidia.com/gpu: 1
              memory: "48Gi"
              cpu: "8"
          volumeMounts:
            - {name: model-cache, mountPath: /models, readOnly: true}
            - {name: dshm, mountPath: /dev/shm}
      volumes:
        - name: model-cache
          persistentVolumeClaim: {claimName: nvme-model-pvc}
        - name: dshm
          emptyDir: {medium: Memory, sizeLimit: 16Gi}
```

#### 步骤 4：上线前压测、灰度放量与一键回滚演练

```bash
# 5) 部署并等待 Pod 就绪
kubectl apply -f deploy/vllm-deployment.yaml
kubectl rollout status deploy/qwen-8b-sft-canary

# 6) 用真实长度分布压测单副本安全 QPS 拐点（检验 TTFT P95 <= 800ms, TPOT P95 <= 50ms）
vllm bench serve \
  --backend openai-chat \
  --base-url http://qwen-8b-sft-canary.svc:8000 \
  --endpoint /v1/chat/completions \
  --model qwen-8b-sft \
  --dataset-name random \
  --random-input-len 1000 \
  --random-output-len 500 \
  --request-rate 8 \
  --num-prompts 400

# 7) 若灰度按 version=canary 分桶监控触发 Burn Rate 告警，秒级切回旧版本
kubectl rollout undo deploy/qwen-8b-sft-canary
```

配套的 Nginx Ingress 5% 灰度流量切分配置（`deploy/canary-ingress.yaml`）：

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: qwen-8b-sft-canary-ingress
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "5"         # 先切 5% 流量进新版本
    nginx.ingress.kubernetes.io/proxy-buffering: "off"     # 流式 SSE 必须关缓冲
    nginx.ingress.kubernetes.io/proxy-read-timeout: "300"
spec:
  rules:
    - host: llm.internal.example.com
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service: {name: qwen-8b-sft-canary-svc, port: {number: 8000}}
```

**上线前必须走完的三项验收演练**：
1. **故障续训演练**：训练跑过 200 步后刻意 `kubectl delete pod` 杀掉一个 Worker，核对新拉起的任务能否从 DCP 自动恢复且 Loss 曲线无缝衔接；
2. **背压验证**：压测速率故意打到安全 QPS 的 1.5 倍，确认网关能及时返回 `429` 保护已接纳请求的 TTFT，而不是拖垮整机；
3. **打包回滚演练**：验证回滚能同时把“模型权重 + Tokenizer + Prompt 模板 + 推理参数”原子退回上一稳定版。

<!--lab:infra-release-->

---

### 工单 417 · 增加批量大小，能救回审核服务的延迟吗 {#case-417}

订单工单 417 里，风险模型的返回包在请求开始后的第 40 ms 到达，发出调用是在第 10 ms。有人看见整个调用用了 30 ms，马上提议把最大批量调到 4。先拆掉一个误会。30 ms 包含客户端打包、网络、服务端排队、模型执行和返回，单个请求无法告诉我们批处理参数是否合适。调大批量会怎样改变下一批请求的等待，才是这次实验要测的事。

#### 给推理服务一份可复现的工作负载

这是一个独立的短文本风险分类器，输入长度已对齐，只有一个模型实例，每次只能执行一个批次。暂不考虑预处理并行、网络耗时以及请求取消。用一组人为构造的到达时刻重放一次短突发。单位均为毫秒。服务端给排队和推理合计的预算是 14 ms，恰好 14 ms 算达标。

| 请求 | A | B | C | D | E | F | G | H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 到达时刻 | 0 | 1 | 2 | 3 | 14 | 15 | 16 | 40 |

测量模型先简化为 `S(b)=4+2b`。每批次有 4 ms 固定开销，之后每条样本多花 2 ms。一个批次里的所有请求在最后同时完成。为什么单位样本成本会下降，单条请求却可能更慢？批量为 1 时每条占用设备 6 ms，自身执行也用 6 ms。批量为 4 时平均只占 3 ms，但这个批次每个请求从开跑到拿到结果都要等 12 ms。14 ms 的预算只剩 2 ms 能用来等队列和同伴。

#### 先拿纸推一遍“最多四个，能跑就跑”

0 ms 只有 A，立即执行，6 ms 返回。此时 B、C、D 已经到齐，合成一个批次，执行 10 ms，16 ms 同时返回。B 从第 1 ms 就开始等，耗时 15 ms，晚了 1 ms。D 的模型执行时间与 B 相同，排队时间却少了 2 ms，所以达标。16 ms 正好到达的 G 也算入下一次决策。E、F、G 同批，在 26 ms 返回。最后 H 独占设备，从 40 执行到 46。

这就是最大批量为 4、额外等候为 0 时的实际批量序列 `1,3,3,1`。有人以为“等待时间为 0”就等于永远单条推理，忽略了上个批次运行时队列会自然积累请求。

换成最多等 3 ms，从队首到达开始计时，满四个立刻跑。A 到 D 在第 3 ms 凑齐，统一在第 15 ms 结束。原来超预算的 B 现在只用 14 ms，A 却从 6 ms 变成了 15 ms。第二批最早到达的 E 从 14 ms 开始计，最多等到 17 ms，并不会等到上一批结束后再重新计 3 ms。H 在第 40 ms 到达，等到 43 ms 仍然孤身一人。

#### 写一个离散事件重放器

调度点只需要知道三个时刻。设备什么时候可用，队首请求什么时候用完额外等候预算，凑齐一批最早是几点。批次可以因为满员或到期开始，但绝不能早于设备空闲。程序读取未来到达数组只是为了把模拟时钟跳到下个事件，决策规则没有查看未来请求的内容。

```python
arrivals = [0, 1, 2, 3, 14, 15, 16, 40]

def replay(times, limit, wait):
    free, i = 0, 0
    batches, latencies = [], []
    while i < len(times):
        ready = max(free, times[i])
        deadline = times[i] + wait
        full = times[i + limit - 1] if i + limit <= len(times) else float("inf")
        start = max(ready, min(full, deadline))
        j = i
        while j < len(times) and j - i < limit and times[j] <= start:
            j += 1
        free = start + 4 + 2 * (j - i)
        batches.append((start, free, j - i))
        latencies.extend(free - a for a in times[i:j])
        i = j
    return batches, latencies

for config in [(1, 0), (4, 0), (4, 3), (4, 10)]:
    batches, lat = replay(arrivals, *config)
    print(config, batches, lat, sum(x > 14 for x in lat))
```

把所有执行区间相加得设备忙碌时间。只在本组固定八条请求之间比较，不能直接除以一个不同长度的观察窗口冒充长期利用率。

| 最大批量 | 额外等待上限 | 批量序列 | 忙碌时间 | 最后完成 | 超过 14 ms 的请求 |
|---:|---:|---|---:|---:|---|
| 1 | 0 | 八个单条 | 48 | 48 | C、D、E、F、G |
| 4 | 0 | 1、3、3、1 | 32 | 46 | B |
| 4 | 3 | 4、3、1 | 28 | 49 | A |
| 4 | 10 | 4、3、1 | 28 | 56 | A、E、F、G、H |

最后两组用了完全一样多的设备时间。等 10 ms 没多凑出一条请求，却让第二批和孤零零的 H 更晚开始。若要求这八笔全达标，表中没有一个方案合格。只比较 GPU 忙碌时间会给出两个“并列第一”，其中一个的超预算数却和逐条推理一样多。若规则允许一个请求超时，剩下两组还要比较违约请求的重要程度、长时间分布和设备成本，不能从这八笔估计稳定的 p99。

<!--lab:infra-case-->

#### 构造一个能推翻本次结论的实验

1. 让最后四个请求也分别在 4、5、6、7 ms 到达。重放同样四种配置，观察第一个批次节约的时间能否传递到后面。此时许多等待来自设备正在忙，调度器的额外等候上限不能限制总排队时间。
2. 把 `4+2b` 改成独立测得的批量耗时表。按输入长度分桶，记录同一批次里填充后的长度。一个短文本与一个极长文本合批，可能让整个批次付出更高成本。
3. 从相同的开放到达流分别压测两个候选配置，单独记录排队、推理、响应传输、超时和拒绝。若只让上一个请求完成才发下一个，服务一慢，压测端也跟着降速，排队反而被藏起来。
4. 统计每秒在截止时间内成功返回的请求数，同时保留所有发出的请求作为分母。只统计成功响应的延迟，会奖励那些主动丢掉慢请求的系统。

我们只模拟了一个先进先出的无状态分类实例。真实部署的动态批处理还可能有优先级、可用模型实例、形状兼容性与延迟策略，参见 [Triton 动态批处理](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/batcher.html)。生成式模型还要在解码轮次间调度未完成序列、回收 KV 页，不能照抄这里的整批完成规则。

**回到工单。** 对 417 本身，审核返回后还有 60 ms 的本机就绪等待。即便把 30 ms 的审核往返优化掉一半，也可能碰到同一个 CPU 配额边界。对整个系统，推理的排队时间仍值得独立优化。验证改进时，既要看模型服务的达标吞吐，也要看整条购买链路最终有没有及时给出可核实的订单结果。

> **跨书实训 8 / 8**　[上一篇 · 模型给出风险分，拦截阈值设在哪里](../机器学习/AI岗数学复习手册.md#case-417)　·　[回到开篇 · 机器很闲，订单线程为什么等了 60 毫秒](../Java校招/04-操作系统.md#case-417)

---

## 22. 高频面试问题

### Q1：训练时 GPU 利用率低（或吞吐上不去）怎么排查？
**答法**：别只盯着 `nvidia-smi` 的 `GPU-Util`（它只代表有没有 Kernel 在跑，不代表算力吃满）。按“**先拆时间轴，再定层**”回答：用 PyTorch Profiler / Nsight 抓 3~5 步 Trace，把单步拆成 DataLoader、H2D、Forward/Backward、通信、Optimizer：
- **GPU 时间轴有大段空白** → 查 DataLoader（小文件随机读、`fork` COW 膨胀、CPU 解码打满、未开 `pin_memory=True` + `non_blocking=True`）或主循环隐蔽同步（每步 `loss.item()`、`empty_cache()`）；
- **GPU 满是碎小 Kernel** → 算子融合 / `torch.compile` / 增大微批 / 开启 FlashAttention；
- **通信段拉长** → 查是否跨机走了慢速以太网而非 IB/RoCE、是否有慢节点（Straggler）或梯度累积未开 `model.no_sync()`。

### Q2：单卡 7B 模型全参微调需要多少显存？放不下怎么办？
**答法**：按 BF16 混合精度 + AdamW 的 **16 字节/参数**口算：权重 2B + 梯度 2B + FP32 主权重 4B + Adam 一阶/二阶矩 8B = **16 B/参数**，7B 静态状态就要 **~112 GB**（还没算激活值和显存碎片），单张 80 GB 卡装不下。解法按代价从低到高：
1. 改用 **LoRA / QLoRA**（冻结主权重，只给极少量适配器参数存优化器状态，7B 可压到 16~24 GB）；
2. 开启 **Gradient Checkpointing**（用约 33% 额外计算换大幅降激活显存）和 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`；
3. 多卡上 **FSDP / ZeRO-2 / ZeRO-3** 分片状态（8 卡 ZeRO-3 单卡静态降到 14 GB），实在卡不够再开 CPU Offload。

### Q3：DDP 为什么比 DataParallel 常用？All-Reduce 在 DDP 里干了什么？
**答法**：DDP 是**一卡一进程**（彻底绕开 Python GIL、各卡显存均衡、原生支持多机），且把参数按反向求导顺序装进 **Bucket（默认 25 MB）**，一个 Bucket 算完立刻在后台流异步 `All-Reduce`，把通信隐藏在前面层的反向计算后面。`All-Reduce` 把各卡对不同样本算出的局部梯度求和/平均并同步回所有卡，保证每张卡用完全一致的梯度更新权重。

### Q4：FSDP / ZeRO-1/2/3 与 DDP 的本质区别？通信量增加了多少？
**答法**：DDP 每卡冗余存全量状态；ZeRO-1 切优化器状态，ZeRO-2 再切梯度，ZeRO-3/FSDP 连参数也切。由于一次 `All-Reduce` 在通信量上严格等价于 `Reduce-Scatter + All-Gather`，**ZeRO-1 和 ZeRO-2 相比 DDP 几乎不增加总通信量**（仍为 $2\Phi$）；ZeRO-3 前向和反向各多一次参数的 `All-Gather`，总通信量约增加到 $1.5\times$（$3\Phi$），工程上靠异步预取（Prefetch）掩盖。

### Q5：TP 和 PP 分别适合放在节点内还是节点间？为什么？
**答法**：**TP 放节点内（NVLink，通常 TP ≤ 8），PP 放节点间（IB/RoCE）**。TP 按列/行切单层矩阵，每个 Transformer Block 前向就要做 2 次 All-Reduce（反向 2 次），通信高频且卡在计算关键路径上，跨机带宽掉一个数量级会直接拖垮；PP 只在阶段边界点对点 Send/Recv 激活张量，通信量小得多，配合 **1F1B 调度** 和足够多的 Micro-batch（$m \ge 4p$）能把流水线气泡压到 15% 以下。

### Q6：分布式训练 Hang 住了怎么排查？
**答法**：千万别只看 Rank 0 的 `NCCL Watchdog Timeout` 报错。① 拉全量 Rank 日志按时间排序，找最早异常退出的进程（常见某卡 OOM、数据损坏或 Python 异常）；② 检查代码里有没有按本卡条件分支调用 Collective 导致死锁；③ 开 `NCCL_DEBUG=INFO`、`NCCL_DEBUG_SUBSYS=INIT,NET`、`TORCH_DISTRIBUTED_DEBUG=DETAIL` 查是否静默回退到慢速 Socket；④ 查 `dmesg` 有无硬件 `Xid 48/79/95` 或 RoCE PFC 暂停帧风暴，跑 `nccl-tests` 测 `busbw` 隔离集群环境问题。

### Q7：为什么 LLM 推理要区分 Prefill 和 Decode？
**答法**：Prefill 并行处理整段 Prompt，是矩阵乘矩阵（GEMM），算术强度高，是**算力受限（Compute-bound）**，决定首字延迟 **TTFT**；Decode 每次只输入 1 个新 Token，却要把全部权重（如 7B BF16 的 14 GB）和历史 KV Cache 从 HBM 完整读一遍，算术强度极低，是**显存带宽受限（Memory-bandwidth-bound）**，决定吐字间隔 **TPOT**。两者资源画像相反，也是大规模集群做 PD 分离的根本原因。

### Q8：KV Cache 显存怎么算？为什么长上下文容易 OOM？
**答法**：公式 $2 \times L \times n_{\text{kv}} \times d_h \times S \times B \times \text{bytes}$。以 8B GQA（32 层、8 KV Head、128 维、BF16）为例，单 Token 占 **128 KB**，4K 上下文单条 512 MB，32K 单条直接飙到 4 GB，它随并发 $B$ 和序列长度 $S$ **线性暴涨**。优化手段包括架构层 **GQA/MQA/MLA**，系统层 **PagedAttention** 消碎片、**Prefix Caching** 复用公共前缀，以及 **FP8/INT8 KV 量化**。

### Q9：Continuous Batching 和 PagedAttention 分别解决什么问题？
**答法**：Continuous Batching 解决**静态批处理中短请求被迫等长请求吐完 EOS** 导致的算力空转，把调度粒度细化到每次 Token 迭代（Iteration-Level）；PagedAttention 借鉴操作系统虚拟内存分页，解决**按 `max_seq_len` 预分配连续 KV 显存**导致的内部浪费和外部碎片（浪费压到 <4%），并天然支持多请求零拷贝共享前缀物理块。

### Q10：为什么模型量化（如 INT4）变小了，有时推理反而变慢？
**答法**：W4A16 仅权重量化的核心收益在于**减少 HBM 权重搬运量**，因此在小 Batch 的 **Memory-bound Decode** 阶段提速显著；但当 Batch 很大或进入 **Compute-bound** 阶段时，INT4 每次算之前都要额外执行**反量化（Dequantize）回 FP16**，如果硬件没有原生低精度 Tensor Core 或反量化 Kernel 开销过高，总耗时反而可能反超 FP16。因此量化后必须在目标硬件和真实并发分布下端到端压测。

<!--lab:infra-quant-->

### Q11：Kubernetes 怎么调度 GPU？为什么训练任务需要 Gang Scheduling？
**答法**：节点安装 NVIDIA 驱动、Container Toolkit 和 Device Plugin，向 Kubelet 上报 `nvidia.com/gpu` 扩展资源，Pod 在 `limits` 中声明整数卡数即可调度（注意多进程训练必须挂载大尺寸 `/dev/shm`）。默认 K8s 逐 Pod 调度，多个多机训练作业同时抢卡时可能各自只拿了一半卡互相死锁；Gang Scheduling（Volcano `minAvailable` / Kueue）保证一个作业的所有 Worker 要么全部分配成功、要么一个都不占。

### Q12：Prometheus 为什么不能把 `user_id` / `request_id` 放进 Label？
**答法**：Prometheus 中每组唯一的 `metric_name + labels` 组合都是一条常驻内存的独立时间序列。高基数 ID 叠加 Histogram 分桶会瞬间制造数千万条序列（Cardinality Explosion），直接把 Prometheus 内存和索引打爆。Metrics 只放低基数可枚举维度（`model_name`、`status_code`），高基数追踪信息放 Logs 和 Traces。

### Q13：大模型推理服务如何做自动扩缩容？
**答法**：不能只盯 `GPU-Util`（滞后且失真），应综合**排队请求数、KV Cache 使用率、TTFT P95** 触发扩容；同时针对 GPU 冷启动慢（1~5 分钟），配合最小热备副本、本地 NVMe/P2P 加速权重加载、周期性定时预扩容，并在网关配好有界队列 + `429` 快速失败和客户端断连取消，防止扩容窗口期雪崩。

### Q14：AI Infra 最核心的工程思维是什么？
**答法**：**先跑通正确基线再谈优化，用实测定位瓶颈（Roofline + Profiler + 排队论），方案复杂度与集群规模匹配，代码/数据/模型/环境全链路可追溯，并且永远默认硬件半夜会挂——提前把异步 Checkpoint 续训、SLO 燃烧率告警和一键回滚演练扎实。**

### Q15：RoCEv2 相比 InfiniBand 有什么工程难点？什么是 PFC 死锁？
**答法**：RoCEv2 跑在成本更低的以太网上，但 RDMA 对丢包极其敏感（一丢包触发 Go-Back-N 重传，吞吐瞬间腰斩），必须配置 **ECN（显式拥塞通知）+ PFC（基于优先级的流控）** 打造无损网络。难点在于水位调优：如果 ECN 没能及时通知发送端降速，交换机会向上游发 **PFC PAUSE 帧**强行停发；一旦某台接收机故障或慢消费，PAUSE 帧会逐跳反压形成“PFC 风暴”甚至环形死锁，把整张网上的无关任务全部卡死。工程上必须保证 ECN 阈值严格低于 PFC 触发水位，并开启交换机 PFC Watchdog 自动解死锁。

### Q16：千卡训练的 Checkpoint 间隔怎么定？扩容后如何跨拓扑恢复？
**答法**：用 **Young-Daly 公式** $T_{\text{opt}} \approx \sqrt{2 \cdot C \cdot \text{MTBF}}$ 权衡保存阻塞时间 $C$ 与故障回滚损失：核心优化是做**异步落盘（Async Checkpoint）**把阻塞时间 $C$ 从几分钟压到十几秒，从而以极低开销把保存频率提高到每 15~30 分钟一次。跨拓扑续训（如 8 卡变 16 卡或坏机缩容）使用 **PyTorch Distributed Checkpoint（DCP）**，保存全局逻辑分片元数据，恢复时各 Rank 按新拓扑自动计算字节区间原地完成 Resharding，无需离线脚本重切权重。

---

## 23. 学习路线

如果你只有业余时间或 2~3 个月准备 AI Infra 岗位，下面把四个阶段拆成可验收的动手清单。每完成一个阶段，务必把压测截图、Profiler 报告和排障记录写进自己的技术博客或 GitHub 仓库——面试官最看重的是你亲手拆过的真实瓶颈，而不是背过的名词。

### 第一阶段：单机与 GPU 性能（2~3 周）
- **必学知识**：Linux 进程/内存/I/O/网络排查命令（看懂 `vmstat`/`iostat`/`ethtool`/`dmesg`）、GPU SIMT、内存层次、Roofline 模型与混合精度。
- **动手实验**：
  1. 在单卡上跑一个 Transformer 微调脚本，故意关闭 `pin_memory` 并在主循环每步打印 `loss.item()`，用 PyTorch Profiler 截出“坏基线”；
  2. 依次开启 `pin_memory=True`、BF16、FlashAttention、`torch.compile` 和去掉隐蔽同步，记录每一步的吞吐提升比例；
  3. 手算一次静态显存（16 B/参数）和 MFU，与 `nvidia-smi` / 实测 tokens/s 对齐，误差控制在 15% 以内。

### 第二阶段：分布式训练与通信（3~4 周）
- **必学知识**：五大 Collective 原语、DDP、FSDP2/ZeRO、TP/PP/CP/EP 原理、Ring/Tree All-Reduce、Rail-Optimized 拓扑与 `nccl-tests`。
- **动手实验**：
  1. 用 `torchrun` 把单卡脚本扩到 2/4 卡 DDP 与 FSDP，分别跑强扩展和弱扩展，画出扩展效率曲线；
  2. 在梯度累积循环里对比加与不加 `with model.no_sync():` 的通信时间占比；
  3. 故意写一个按 `loss.item()` 分支调用 `dist.all_reduce` 的代码制造一次 NCCL Hang，用 `NCCL_DEBUG=INFO` 与全量 Rank 日志完整定位。

### 第三阶段：大模型推理与服务化（3~4 周）
- **必学知识**：Prefill/Decode 差异、KV Cache 手算、PagedAttention、Continuous Batching、Chunked Prefill、W4A16/FP8 量化、推测解码、Multi-LoRA 与缓存亲和路由。
- **动手实验**：
  1. 用 vLLM 部署一个 7B/8B 开源模型，写好关闭 `proxy_buffering` 的流式代理；
  2. 用 `vllm bench serve` 开放到达流压出 `QPS vs TTFT/TPOT` 拐点曲线，算出单卡安全 QPS 与每百万 Token 成本；
  3. 对比开启 `--enable-prefix-caching`、AWQ/FP8 量化前后在不同并发下的延迟与吞吐变化（验证 W4A16 在高并发下是否反慢）。

### 第四阶段：云原生调度与 MLOps（2~3 周）
- **必学知识**：Docker GPU 镜像规范、K8s Device Plugin、Volcano/Kueue Gang Scheduling、MIG vs MPS、MLflow S3 指针模式、Argo DAG、Prometheus SLO Burn Rate 告警。
- **动手实验**：
  1. 走完第 21 章的端到端项目命令链（`train -> dcp/mlflow -> vllm serve -> k8s deploy -> bench`）；
  2. 演练一次“训练跑过 200 步后杀掉一个 Worker，从 DCP 自动续训并核对 Loss 无缝衔接”；
  3. 演练一次“压测打到 1.5x 安全 QPS 触发网关 `429` 背压与 Burn Rate 告警，然后执行一键回滚”。

---

## 24. 一页速记

### 常见 GPU 硬件 Roofline 拐点速查表（心算与面试白板必备）

| GPU 型号 | 显存容量 | HBM/GDDR 带宽 | BF16/FP16 稠密峰值 | **算力拐点 (Ridge Point)** | 机内互联 |
|---|---:|---:|---:|---:|---|
| **RTX 4090** | 24 GB | 1.0 TB/s | 165 TFLOP/s（FP16 累加） | **~165 FLOP/B** | PCIe Gen4 (64 GB/s) |
| **L40S** | 48 GB | 0.86 TB/s | 362 TFLOP/s | **~420 FLOP/B** | PCIe Gen4 (64 GB/s) |
| **A100 80GB SXM** | 80 GB | 2.0 TB/s | 312 TFLOP/s | **~156 FLOP/B** | NVLink 3 (600 GB/s) |
| **H100 80GB SXM** | 80 GB | 3.35 TB/s | 989 TFLOP/s | **~295 FLOP/B** | NVLink 4 (900 GB/s) |
| **H200 141GB SXM** | 141 GB | 4.8 TB/s | 989 TFLOP/s | **~206 FLOP/B** | NVLink 4 (900 GB/s) |

> **一眼看懂拐点**：算力涨得比显存带宽快得多——从 A100（156）到 H100（295）再到 L40S（420），你需要更大的 Batch 或更高的算子融合度，才能跨过拐点喂饱 Tensor Core；H200 把显存带宽拉到 4.8 TB/s，拐点回落到 206，对 Memory-bound 的 LLM Decode 收益极大。

### 核心公式与排障口诀

```text
【底层直觉】
- 优化先拆时间轴（阿姆达尔定律）：Compute / Memory / I/O / Latency 四类瓶颈解法完全不同。
- Roofline：算术强度 < 硬件拐点 = 带宽受限（融合/量化/增批）；反之算力受限（Tensor Core/低精度）。
- 通信耗时：T(M) = α + M/β（小包看延迟 α，大包看带宽 β）；nvidia-smi GPU-Util ≠ 算力吃满。

【训练与并行】
- 混合精度 AdamW 静态显存 = 16 B/参数（2B 权重 + 2B 梯度 + 12B FP32 优化器状态）。
- 训练算力：6Φ FLOPs/token（前向 2Φ + 反向 4Φ；重算变 8Φ；长上下文加 12·L·d·S）。
- DDP：复制模型、切数据、25MB Bucket 异步 All-Reduce；梯度累积中间步必加 no_sync()。
- ZeRO-1/2/3 & FSDP：依次切优化器、梯度、参数；1/2 几乎不增通信，3 增至 ~1.5x。
- TP 放机内（NVLink，每层 2 次 All-Reduce）；PP 放机间（点对点，1F1B + m ≥ 4p 压气泡）。
- nccl-tests：busbw = algbw × 2(N-1)/N；Hang 排障先看全量 Rank 日志，再查 Xid 与 NCCL_DEBUG。

【大模型推理】
- Prefill = Compute-bound（看 TTFT）；Decode = Memory-bandwidth-bound（看 TPOT）。
- KV Cache = 2 × L × n_kv × d_h × S × B × bytes（GQA/PagedAttention/Prefix Cache/FP8 减压）。
- 排队论：利用率 >85% 后 W_q 指数爆炸，在线服务按 ~70% 水位 + N+1 规划。
- Continuous Batching 消短等长；Chunked Prefill 防长输入卡住 Decode；W4A16 需目标硬件实测。

【调度、观测与容灾】
- K8s：Device Plugin 暴露 GPU；多机训练用 Volcano/Kueue Gang Scheduling；多租户推理优先 MIG 而非 MPS。
- 观测：Metrics 禁放高基数 Label；用 1h/5m 多窗 SLO Burn Rate 告警；灰度按版本分桶 + 统计检验。
- 容灾：最优保存间隔 T_opt = √(2·C·MTBF)；DCP 跨拓扑续训 + 原子落盘；权重用 safetensors 防 pickle 注入。
```

---

## 25. 关联笔记与官方资料

### 本地关联笔记

- [机器学习快速入门](../%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0/%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0%E5%BF%AB%E9%80%9F%E5%85%A5%E9%97%A8%EF%BC%9A%E4%BB%8E%E5%9F%BA%E6%9C%AC%E6%A6%82%E5%BF%B5%E5%88%B0%E5%AE%8C%E6%95%B4%E5%AE%9E%E8%B7%B5.md)
- [深度学习快速入门](../%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0/%E6%B7%B1%E5%BA%A6%E5%AD%A6%E4%B9%A0%E5%BF%AB%E9%80%9F%E5%85%A5%E9%97%A8%EF%BC%9A%E4%BB%8E%E7%A5%9E%E7%BB%8F%E7%BD%91%E7%BB%9C%E5%88%B0%20Transformer.md)
- [Agent 开发学习笔记](Agent%20%E5%BC%80%E5%8F%91%E5%AD%A6%E4%B9%A0%E7%AC%94%E8%AE%B0%EF%BC%9A%E4%BB%8E%E5%8E%9F%E7%90%86%E3%80%81%E6%8A%80%E6%9C%AF%E6%A0%88%E5%88%B0%E5%B7%A5%E7%A8%8B%E8%90%BD%E5%9C%B0.md)
- [Hermes、OpenClaw、Codex 与 Claude Code](../20260419_Hermes_Agent/Hermes%E3%80%81OpenClaw%E3%80%81Codex%20%E4%B8%8E%20Claude%20Code%EF%BC%9AAgent%20%E4%B8%8E%20CLI%20%E5%AD%A6%E4%B9%A0%E7%AC%94%E8%AE%B0.md)
- [仓颉 AI 编译器岗位面试速记](%E4%BB%93%E9%A2%89%20AI%20%E7%BC%96%E8%AF%91%E5%99%A8%E5%B2%97%E4%BD%8D%E9%9D%A2%E8%AF%95%E9%80%9F%E8%AE%B0%EF%BC%9A%E7%BC%96%E8%AF%91%E5%99%A8%E5%9F%BA%E7%A1%80%E3%80%81AI%20Coding%20Agent%20%E4%B8%8E%E5%B7%A5%E7%A8%8B%E5%AE%9E%E8%B7%B5.md)

### 官方资料

- [PyTorch Distributed Overview](https://docs.pytorch.org/tutorials/beginner/dist_overview.html)
- [PyTorch Distributed](https://docs.pytorch.org/docs/stable/distributed.html)
- [PyTorch FSDP](https://docs.pytorch.org/docs/stable/fsdp.html)
- [CUDA Programming Guide](https://docs.nvidia.com/cuda/cuda-programming-guide/index.html)
- [NCCL Documentation](https://docs.nvidia.com/deeplearning/nccl/)
- [Kubernetes GPU Scheduling](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/)
- [Kubernetes Device Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/)
- [Ray Train Overview](https://docs.ray.io/en/latest/train/overview.html)
- [MLflow Tracking](https://mlflow.org/docs/latest/tracking)
- [vLLM Documentation](https://docs.vllm.ai/)
- [NVIDIA Triton Inference Server](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/)
- [Prometheus Data Model](https://prometheus.io/docs/concepts/data_model/)
- [OpenTelemetry Signals](https://opentelemetry.io/docs/concepts/signals/)

---

## 结语

学完这本笔记后，最好的检验方式不是把目录再背一遍，而是找一台带卡的机器，亲手把一条完整的链路跑起来：抓一次 Profiler 火焰图、手算一次显存和 MFU 与实测对齐、在多卡训练中途杀掉一个进程看它能不能从 Checkpoint 续上、再用压测脚本把自己的推理服务打到拐点，看看排队时间到底是从哪一秒开始失控的。

等你亲手排过几次 OOM、NCCL Hang 和线上 TTFT 尖刺，这些概念就会从纸面公式变成你的肌肉记忆。
