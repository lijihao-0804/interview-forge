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

如果说算法工程师核心回答“**模型结构和损失函数怎么设计才能效果更好**”，那么 AI Infra 工程师核心回答：

- **供数与算力**：数据怎么稳定喂给 GPU，不让昂贵的卡空转；
- **扩展性**：单卡跑不下的模型怎么切到多卡、多机，且扩展效率不崩；
- **可靠性**：跑了几天的训练任务挂了一台机器，怎么在几分钟内无损恢复；
- **推理效率**：大模型上线后，怎么在延迟（TTFT/TPOT）和吞吐之间拿到最优性价比；
- **可追溯与治理**：线上模型出问题时，能否精准回溯到当时的代码、数据快照、镜像和参数，并一键回滚。

### 1.1 AI Infra 与传统后端 / 云原生的区别

AI Infra 建立在操作系统、网络、存储、容器与分布式系统之上，但工作负载特征显著不同：

| 维度 | 传统后端 / 微服务 | AI Infra（训练与大模型推理） |
|---|---|---|
| 核心稀缺资源 | CPU、内存、磁盘 I/O | GPU 算力、HBM 显存容量与带宽、NVLink/RDMA 网络 |
| 任务形态 | 短请求、无状态为主、水平扩缩快 | 训练持续数小时至数周、强同步；推理冷启动慢（几十秒到数分钟） |
| 状态与容错 | 单请求失败直接重试或切副本 | 训练是强一致状态机，靠 Checkpoint 恢复；单卡慢会拖慢全集群 |
| 内存特征 | 相对稳定、按请求分配 | 训练存参数/梯度/优化器/激活；LLM 推理有动态增长的 KV Cache |
| 发布门禁 | 单测、接口正确性、P99 延迟 | 系统 SLO + 模型质量评测 + 数据/分词器版本一致性 |

### 1.2 常见岗位方向

| 方向 | 核心职责 | 关键技术 |
|---|---|---|
| 训练框架 / 分布式训练 | 让大模型跑得下、跑得快、挂了能恢复 | PyTorch DDP/FSDP、DeepSpeed、Megatron、NCCL |
| GPU / CUDA 性能工程 | 榨干硬件算力与带宽，写/调高性能算子 | CUDA、Triton、FlashAttention、Nsight Profiler |
| 推理平台 / 引擎 | 降低单 Token 成本与尾延迟，提升吞吐 | vLLM、SGLang、TensorRT-LLM、KV Cache、量化 |
| 集群调度 / 云原生 | 提高集群利用率，做好多租户与拓扑感知 | Kubernetes、Device Plugin、Volcano/Kueue、Slurm |
| 数据基础设施 | PB 级语料清洗、去重、分片与高速流式读取 | 对象存储、Parquet/WebDataset、Ray Data、Spark |
| ML Platform / MLOps | 实验追踪、模型注册、CI/CD、可观测性与 FinOps | MLflow、Argo/Airflow、Prometheus、OpenTelemetry |

### 1.3 看清一轮训练的时间都花在哪

优化的第一步永远是**拆时间**，而不是凭感觉加卡。一个训练 Step 由“数据准备 → H2D 拷贝 → 前向计算 → 反向与梯度同步 → 参数更新”构成。如果数据读取占了 60%，就算把 GPU 算力提速 4 倍，整步耗时也缩不了一半（阿姆达尔定律）。

<!--lab:infra-step-->

---

## 2. AI Infra 岗位知识地图

AI Infra 涉及的组件很多，但本质上只有两条主线：**训练链路（数据 → GPU → 网络 → Checkpoint）**与**推理链路（请求 → 调度 → 计算/KV Cache → 返回）**，外加底层的**系统/调度/可观测性**底座。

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

不要一上来就去背几十个开源平台的名字，按“**从单机到集群、从训练到推理、从能跑到稳跑**”的顺序推进最高效：

```text
Linux / 存储 / 网络基础
  → GPU 架构与 PyTorch 单卡 Profiling
  → 分布式概念与 DDP
  → FSDP / ZeRO 与 3D 并行（TP/PP/EP）+ NCCL
  → LLM 推理（KV Cache / PagedAttention / 量化）与 Serving 架构
  → Docker / Kubernetes GPU 调度
  → MLOps、可观测性、容灾与成本规划
```

### 2.2 把系统看成一条“供给链”

无论是训练读样本，还是推理处理请求，系统都像一条串联流水线：**存储读取 → CPU 解码/预处理 → 内存队列 → GPU 计算**。整条链路的真实吞吐取决于**最慢的那一环**，而队列积压的位置就是瓶颈的直接信号——哪一段前面的队列长期打满、后面的队列长期为空，瓶颈就在那一段。

<!--lab:infra-supply-->

---

## 3. Linux 与系统基础

AI 任务最终都是运行在 Linux 上的进程。不会看操作系统指标，遇到“训练慢”“进程莫名退出”时就只能盲猜。

### 3.1 进程、线程与 Python GIL

- **进程**：拥有独立虚拟地址空间，是资源隔离和故障边界；崩溃不会直接污染其他进程内存。
- **线程**：共享进程地址空间，切换轻，但共享数据要加锁。
- **Python GIL**：同一时刻只允许一个线程执行 Python 字节码。纯 Python 的 CPU 密集预处理（如正则清洗、JSON 解析）开多线程无法跑满多核，必须用多进程（`DataLoader(num_workers>0)`）或 C++/Rust 扩展；但底层 C/CUDA 算子在执行时会释放 GIL。
- **为什么 DDP 用多进程而非多线程**：PyTorch DDP 采用“**一张 GPU 一个进程**”，绕开 GIL 争抢，避免单进程调度多卡的 Python 开销，同时天然兼容跨机扩展。

### 3.2 虚拟内存、Page Cache 与四类 OOM

Linux 给每个进程分配虚拟地址空间，按需映射到物理内存页。文件读取后会被缓存在内核的 **Page Cache** 中：

- **冷读 vs 热读**：第二轮 Epoch 读取速度突然翻倍，往往只是数据全部进了 Page Cache，并不代表磁盘或对象存储变快了。做数据吞吐基准测试时必须区分冷缓存和热缓存。
- **Swap 陷阱**：内存不足时内核把冷页换出到磁盘（Swap），训练进程一旦发生频繁换页，性能会断崖式下跌，生产训练节点通常关闭 Swap。

<!--lab:infra-cache-->

AI 任务中常见的 **OOM 有四种来源**，排查时必须分清：

| OOM 类型 | 典型现象 / 日志 | 常见原因与解法 |
|---|---|---|
| **CUDA OOM** | `torch.OutOfMemoryError: CUDA out of memory` | batch 过大、序列过长、激活未释放、显存碎片 → 降微批、开激活重算、分片、检查张量泄漏 |
| **Linux OOM Killer** | 进程突然消失，退出码 `137`（128+9），`dmesg` 见 `Killed process` | CPU 内存耗尽（如 DataLoader worker 复制大对象、加载超大 checkpoint）→ 减少 worker、用共享内存/memmap |
| **容器 cgroup OOM** | Pod 状态 `OOMKilled`（退出码 `137`） | 超过 K8s `limits.memory`（注意 Page Cache 也会计入 cgroup 内存统计）→ 调大 limit 或控缓存 |
| **`/dev/shm` 空间不足** | `Bus error` 或 `Unexpected bus error encountered in worker` | Docker 默认 `/dev/shm` 仅 64 MB，PyTorch DataLoader 用共享内存传 Tensor → 挂载大尺寸 `emptyDir(medium: Memory)` |

### 3.3 文件描述符、信号与优雅退出

- **文件描述符（FD）**：打开的文件、Socket、Pipe 都占 FD。高并发推理或大量小文件读取容易触发 `Too many open files`，需通过 `ulimit -n` 或 systemd/容器配置调大上限。
- **信号处理**：调度器抢占或缩容时会先发 `SIGTERM`（允许进程捕获，保存 Checkpoint 后优雅退出），超时后再发 `SIGKILL`（`kill -9`，无法捕获，直接强杀）。写训练脚本时应注册 `SIGTERM` 处理器以减少算力浪费。

### 3.4 必会的 Linux 诊断工具箱

| 怀疑方向 | 常用命令 | 重点看什么 |
|---|---|---|
| CPU 瓶颈 | `top -H` / `htop` / `pidstat 1` / `py-spy` | 单核是否打满、用户态 vs 内核态、Python 火焰图 |
| 内存问题 | `free -h` / `vmstat 1` / `dmesg -T \| grep -i oom` | RSS 增长趋势、Page Cache、是否触发 OOM Killer |
| 磁盘 I/O | `iostat -xz 1` / `iotop` | `%util`、`await`、顺序大块吞吐 vs 随机小 IOPS |
| 网络问题 | `ss -s` / `sar -n DEV 1` / `ethtool -S` | 带宽打满、TCP 重传、网卡丢包（`rx_dropped`） |
| GPU 状态 | `nvidia-smi dmon -s pucvmet` / `dcgmi` | SM 利用率、显存占用、功耗/温度降频、ECC/Xid 错误 |

---

## 4. CPU、内存、存储与网络

### 4.1 性能瓶颈的四种类型

所有性能问题最终都能归到四类瓶颈之一，不同瓶颈的优化手段完全不同：

- **Compute-bound（计算受限）**：算子本身计算量极大（如大矩阵乘法 GEMM、Prefill 阶段）。优化方向：用 Tensor Core、降精度（BF16/FP8）、换更高算力卡。
- **Memory-bound（显存带宽受限）**：计算简单但读写数据量大（如 LayerNorm、Softmax、逐元素激活、LLM Decode 阶段）。优化方向：算子融合（减少 HBM 读写次数）、量化压缩权重体积。
- **I/O-bound（供数受限）**：GPU 算完一批后空等磁盘、对象存储或 CPU 预处理。优化方向：合并小文件为 Shard、增加预取、离线预处理。
- **Latency-bound（延迟/调度受限）**：大量极小 Kernel 启动开销、频繁 CPU-GPU 同步（如每步 `loss.item()`）或网络小包往返。优化方向：CUDA Graph、算子融合、批量提交。

> **常见坑**：`nvidia-smi` 里的 `GPU-Util` 只表示过去采样窗口内“有多大比例的时间至少有一个 CUDA Kernel 在跑”，**不代表算力跑满了**。一个纯搬运数据或只占 1% SM 的 Kernel 也能让 `GPU-Util` 显示 99%。真正衡量算力利用率要看 Nsight 的 SM Occupancy / Tensor Core 活跃度或 MFU。

### 4.2 存储层次与 DataLoader 供数

AI 系统的存储金字塔从快到慢、从贵到便宜依次为：

| 存储层级 | 典型带宽量级 | 容量量级 | 典型用途 |
|---|---|---|---|
| **GPU HBM** | 1.5 ~ 8 TB/s | 24 ~ 192 GB/卡 | 权重、梯度、优化器状态、激活、KV Cache |
| **主机内存（DDR5）** | 100 ~ 400 GB/s | 256 GB ~ 2 TB/机 | 数据解码缓存、Pinned Memory、CPU Offload |
| **本地 NVMe SSD** | 3 ~ 14 GB/s（单盘） | 数 TB ~ 数十 TB | 高速本地缓存、Checkpoint 异步落盘缓冲 |
| **并行文件系统（Lustre/GPFS）** | 数十 ~ 数百 GB/s（集群） | PB 级 | 多机共享训练数据集与 Checkpoint |
| **对象存储（S3/OSS/COS）** | 高聚合吞吐、高单次延迟 | 无限扩展 | 原始语料、分片数据集、模型制品归档 |

对象存储不是 POSIX 文件系统：单次 HTTP GET 延迟几十毫秒，不适合直接存几百万张散装图片。标准做法是打包成大 Shard（如 100 MB ~ 1 GB）顺序流式读取，再配合异步预取队列把数据提前送进主机内存，平滑掉偶发的慢批次。

<!--lab:infra-loader-->

### 4.3 网络基础与高性能互联

- **带宽（Bandwidth）**：链路单位时间最大传输量（如 400 Gbps ≈ 50 GB/s）。
- **延迟（RTT）**：数据包往返一次的时间。小消息同步（如 Barrier、小梯度 All-Reduce）受 RTT 支配，大消息传输受带宽支配。
- **TCP vs RDMA**：传统 TCP 经过内核协议栈和多次内存拷贝，占用大量 CPU；**RDMA（Remote Direct Memory Access）** 允许网卡直接读写远端内存（甚至通过 GPUDirect RDMA 直接读写远端 GPU 显存），绕过内核与 CPU，大幅降低延迟和抖动。
- **常见互联技术**：
  - **节点内**：PCIe（Gen4 x16 双向约 64 GB/s，Gen5 x16 约 128 GB/s）vs **NVLink / NVSwitch**（如 A100 600 GB/s、H100 900 GB/s 双向带宽，相差近一个数量级）。
  - **节点间**：以太网（TCP）、**RoCEv2**（基于无损以太网的 RDMA，需配置 PFC/ECN 防丢包）、**InfiniBand（IB）**（原生无损低延迟 RDMA 网络，超算和万卡集群主流）。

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

### 5.2 GPU 内存层次与算子优化本质

| 内存层级 | 作用域 | 延迟（相对） | 带宽（相对） | 特点 |
|---|---|---|---|---|
| **Register（寄存器）** | 单线程私有 | ~1 cycle | 最高 | 用太多会降低每个 SM 同时驻留的线程数（Occupancy 下降） |
| **Shared Memory / L1** | 同 Block 共享 | ~20-30 cycles | 极高 | 程序员可显式控制的片上 SRAM（通常几十到两百 KB/SM） |
| **L2 Cache** | 全 GPU 共享 | ~200 cycles | 高 | 硬件自动管理，容量几十 MB |
| **Global Memory（HBM）** | 全 GPU 共享 | ~400+ cycles | 1.5 ~ 8 TB/s | 主显存，容量 24 ~ 192 GB，带宽是绝大多数非矩阵算子的瓶颈 |

> **一句话理解 FlashAttention 等高性能算子**：它们并没有减少浮点运算次数，而是把原本要反复写回 HBM 再读出来的中间矩阵，通过分块（Tiling）全部留在片上 Shared Memory / Register 里算完，大幅减少 HBM 读写次数。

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
- 当静态状态装得下、但一拉长序列或增大 batch 就 OOM 时，瓶颈是激活值。此时开启 **Gradient Checkpointing（激活重算）**——只存每层入口的激活，反向时重新算一遍该层前向，用 **~33% 的额外计算时间**换取 **大幅降低激活显存**。

<!--lab:infra-memory-->

### 6.3 算子融合与 `torch.compile`

逐元素操作（如 `x = x + bias; x = gelu(x); x = dropout(x)`）如果拆成 3 个独立 Kernel 执行，每个 Kernel 都要把大张量从 HBM 读进来、算完再写回 HBM，产生 **6 次 HBM 读写** 和 3 次 Kernel 启动开销。

**算子融合（Operator Fusion）**把这三个操作合成一个 Kernel：数据从 HBM 读一次到寄存器，连续做完加偏置、GELU、Dropout，最后只写回 HBM 一次（**2 次 HBM 读写**）。在 PyTorch 2.x 中，最省事的融合入口就是 `model = torch.compile(model)`，它通过 TorchDynamo 抓计算图、TorchInductor 生成融合后的 Triton Kernel。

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

### 6.5 单卡优化标准顺序（避坑清单）

1. **先建正确基线**：固定随机种子，确认 loss 正常收敛。
2. **Profile 找最大头**：看 GPU 时间轴有没有大段空白（CPU/DataLoader 瓶颈）还是全是碎小 Kernel（启动/同步瓶颈）。
3. **开混合精度 + 高效算子**：BF16（或 FP16+GradScaler）、FlashAttention / `F.scaled_dot_product_attention`。
4. **消掉隐蔽同步**：去掉训练循环里每步的 `loss.item()`、`print(tensor)`、频繁 `torch.cuda.empty_cache()`。
5. **调大有效 Batch**：尽量吃满 GPU，显存不够时优先开 Gradient Checkpointing 或梯度累积。
6. **开 `torch.compile`**：收益立竿见影，最后实在有热点再考虑手写 Triton / CUDA Kernel。

---

## 7. 分布式系统基本概念

从单卡走向多卡、多机时，程序从“单进程顺序执行”变成“多进程协同计算”，必须先统一术语和通信原语。

### 7.1 Rank、World Size 与 Process Group

- **World Size**：参与本次分布式训练的总进程数（例如 4 机 × 8 卡 = 32）。
- **Rank**：当前进程在全局的唯一编号（`0` 到 `World Size - 1`）。通常只在 `Rank 0` 打日志、写评估指标，避免日志刷屏或写冲突。
- **Local Rank**：当前进程在本机内的编号（`0` 到 `7`），用于绑定本机 GPU（`torch.cuda.set_device(local_rank)`）。
- **Process Group（通信组）**：并非所有通信都要全局参与。3D 并行中，同一台机器的 8 张卡组成一个 TP 组，不同机器相同卡号的卡组成 DP 组，各自独立通信。

### 7.2 五大 Collective Communication（集合通信）

| 原语 | 干什么 | 数据流直觉 | 典型场景 |
|---|---|---|---|
| **Broadcast** | 1 发给 N | Rank 0 持有一份数据，拷贝给所有 Rank | 初始化时同步模型权重 |
| **All-Reduce** | N 汇总后还给 N | 各卡有不同张量，求和/求平均后每张卡都拿到相同结果 | DDP 梯度同步、TP 层输出合并 |
| **Reduce-Scatter** | 汇总并切分 | 等价于 All-Reduce 后每人只留自己那 $1/N$ 块 | FSDP / ZeRO-2/3 梯度分片 |
| **All-Gather** | N 拼成完整给 N | 每卡各持 $1/N$ 块，拼成完整张量每卡各拿一份 | FSDP / ZeRO-3 前向/反向临时聚合参数 |
| **All-to-All** | N 对 N 个性化交换 | 每卡发给其他每卡的数据都不同（矩阵转置） | MoE（Expert Parallel）的 Token 路由分发 |

> **关键等价关系**：一次 **All-Reduce** 在数学和通信量上等价于 **一次 Reduce-Scatter + 一次 All-Gather**。理解了这一点，就能一眼看懂为什么 FSDP/ZeRO-2 相比 DDP **几乎没有增加总通信量**。

### 7.3 同步屏障（Barrier）与木桶效应（Straggler）

同步训练要求所有卡在同一轮迭代末尾同步梯度。只要其中**任意一张卡**因为磁盘抖动、网络丢包或温度降频慢了 200 ms，其余 31 张卡都必须在通信点干等 200 ms——这就是 **Straggler（慢节点）效应**。

- 集群规模越大，遇到 Straggler 的概率越高。
- 业务代码里**不要乱加 `dist.barrier()`**，集合通信本身已隐含同步语义；只在确实需要全局文件可见性（例如 Rank 0 下载完数据集后其他 Rank 再读）时使用。

<!--lab:infra-barrier-->

### 7.4 容错与原子 Checkpoint

多机训练中某张卡挂了，默认行为是整作业退出并从最近一次 Checkpoint 重启恢复。写 Checkpoint 时绝不能直接覆盖旧文件（写到一半进程崩了会得到半残文件），标准做法是：**写入临时目录/文件名 → `fsync` 落盘 → 原子 `rename` 或写完成标记文件（`_SUCCESS`）**。

---

## 8. 分布式训练

### 8.1 Data Parallel 与 DDP 工作原理

**DDP（DistributedDataParallel）** 是最简单、最常用的多卡扩展方式：

1. **初始化**：每张卡保存一份**完全相同的模型参数**。
2. **数据切分**：通过 `DistributedSampler` 把一个全局 Batch 均分给 $N$ 张卡，每卡算不同的样本。
3. **前向与反向**：各卡独立跑前向和反向，算出各自的局部梯度。
4. **梯度桶与计算通信重叠**：DDP 不会傻等整张图的反向全部算完再发通信，而是把参数按反向顺序装进一个个 **Bucket（默认约 25 MB）**；一旦某个 Bucket 里的梯度算完，立刻在后台流发起异步 `All-Reduce`，与前面层的反向计算**重叠执行**。
5. **参数更新**：所有卡拿到完全一致的平均梯度，各自执行 `optimizer.step()`，权重自然保持同步。

全局有效 Batch Size 为：
$$B_{\text{global}} = B_{\text{per\_gpu}} \times N_{\text{gpu}} \times N_{\text{grad\_accum}}$$

> **调参注意**：卡数翻倍而单卡 Batch 不变时，$B_{\text{global}}$ 会翻倍。如果不相应调大学习率（如线性缩放或平方根缩放）并配合 Warmup，收敛速度或最终精度可能变差。

### 8.2 DDP 最小可运行骨架

使用 `torchrun --nproc_per_node=4 train_ddp.py` 启动（`torchrun` 会自动注入 `RANK`、`LOCAL_RANK`、`WORLD_SIZE`、`MASTER_ADDR`、`MASTER_PORT`）：

```python
import os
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

    for epoch in range(num_epochs):
        sampler.set_epoch(epoch)  # 必须调用，否则每个 epoch 洗牌顺序相同
        for x, y in loader:
            x = x.to(local_rank, non_blocking=True)
            y = y.to(local_rank, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(x), y)
            loss.backward()
            optimizer.step()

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
- **弱扩展（Weak Scaling）**：保持每卡 Batch 不变，总 Batch 随卡数线性增加（大模型预训练常用，理想效率接近 90%+）。
- **强扩展（Strong Scaling）**：固定总 Batch 不变，增加卡数后每卡 Batch 变小；当单卡 Batch 小到吃不满 GPU 算力且通信占比飙升时，效率会迅速下降。

<!--lab:infra-ddp-->

**DDP 常见坑**：
1. 忘了调用 `sampler.set_epoch(epoch)`，导致每个 Epoch 数据顺序完全一样。
2. 梯度累积时，中间步没有用 `with model.no_sync():`，导致每个 micro-batch 都做了一次多余的 All-Reduce。
3. 验证阶段只在 Rank 0 跑且内部触发了分布式同步操作，导致其他 Rank 一直卡死到超时。

---

## 9. 大模型并行策略

当单卡装不下模型静态状态（例如 7B 需 ~112 GB、70B 需 ~1.1 TB）或长上下文激活爆显存时，DDP 就无能为力了，必须把模型、状态或序列切分到多张卡上。

多维并行把所有 GPU 组织成一个多维逻辑网格（**Device Mesh**），例如 16 张卡可以排成 `DP=2 × PP=2 × TP=4`：每张卡同时属于 3 个正交的通信组，只在对应维度内做集合通信。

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

### 9.2 Tensor Parallelism（TP，张量并行）

TP 把**单层内部的大矩阵乘法**切到多张卡上并行算（以 Megatron-LM 为代表）：

- **MLP 层**：第一个线性层按**列切分（Column Parallel）**，各卡算完直接接激活函数，**无需通信**；第二个线性层按**行切分（Row Parallel）**，各卡算出局部乘积后，做一次 **All-Reduce** 合并输出。
- **Attention 层**：天然按 Attention Head 维度切分（列并行），输出投影层按行并行，最后做一次 **All-Reduce**。

这样每个 Transformer Block 前向只需 **2 次 All-Reduce**（Attention 后 1 次，MLP 后 1 次），反向对称也只需 2 次。

> **选型铁律**：TP 每层都要同步通信，对带宽和延迟极其敏感，**通常只放在单机 NVLink 内部（如 TP ≤ 8）**，尽量不要跨机做 TP。

<!--lab:infra-tensor-->

### 9.3 Pipeline Parallelism（PP，流水线并行）

PP 按**层（Layer）**切分模型，例如 32 层模型分成 4 段（Stage），每张卡放 8 层。

如果一次只送整个 Batch 穿过 4 张卡，任意时刻只有 1 张卡在干活，3 张卡在空转。解法是把一个 Batch 切成 $m$ 个 **Micro-batch** 依次推进：
- **GPipe**：先把 $m$ 个 Micro-batch 的前向全部跑完，再跑反向。优点是简单，缺点是必须把 $m$ 份激活全存显存里，峰值显存高。
- **1F1B（One Forward One Backward）**：进入稳态后每张卡交替执行“1 次前向 + 1 次反向”，算完反向立刻释放对应激活，显存峰值只与流水线级数 $p$ 相关，不再随 $m$ 线性暴涨。

无论哪种调度，流水线开头和结尾都有不可避免的**气泡（Bubble）**，气泡占比近似为：
$$\text{Bubble Ratio} \approx \frac{p - 1}{m + p - 1}$$
可见当微批数 $m \gg p$（通常取 $m \ge 4p$）时，气泡才能压到较低水平。PP 阶段间只传激活张量（点对点 Send/Recv），通信量比 TP 小得多，适合**跨机扩展**。

<!--lab:infra-bubble-->

### 9.4 Sequence / Context Parallelism（SP / CP）

训练 32K、128K 超长上下文时，即便开了 TP，LayerNorm、Dropout 和长序列 Attention 的激活仍会撑爆显存：
- **Megatron Sequence Parallel (SP)**：在 TP 组内，把非张量并行的区域（LayerNorm / Dropout）沿序列维度切分，顺便把原本的 All-Reduce 拆成 Reduce-Scatter + All-Gather，**零额外通信**省下大量激活显存。
- **Context Parallel (CP / Ring Attention / DeepSpeed Ulysses)**：专门针对超长序列 Attention，把 Token 序列分到多张卡，边计算局部 Attention 边环形传递 KV 块（Ring Attention）或用 All-to-All 转置 Head 维度（Ulysses）。

### 9.5 Expert Parallelism（EP）与 MoE

MoE（Mixture of Experts）每层有多个前馈网络“专家”，但每个 Token 经路由器（Router）只激活其中 Top-$k$（如 Top-2）个专家，实现“**大参数量、低单 Token 计算量**”。

- **EP 机制**：不同专家放在不同 GPU 上，前向时通过 **All-to-All** 把 Token 发给对应专家所在卡，算完再 All-to-All 发回原卡。
- **核心难题**：**路由负载不均**。如果某个热门专家涌入过多 Token，要么触发 **Token Dropping**（超出 Capacity Factor 的 Token 直接丢弃，损精度），要么拖慢整批成为 Straggler。训练中通常要加辅助负载均衡损失（Auxiliary Load Balancing Loss）。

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

---

## 10. 通信、NCCL 与集群网络

NCCL（NVIDIA Collective Communications Library）是 NVIDIA 提供的 GPU 集合通信底层库，PyTorch DDP/FSDP、DeepSpeed、Megatron 的通信最终都落到 NCCL 执行。

### 10.1 Ring All-Reduce 与 Tree All-Reduce

假设有 $N$ 张卡，每张卡有一个大小为 $M$ 的梯度张量需要做 All-Reduce：

- **Ring All-Reduce（带宽最优）**：把 $N$ 张卡连成一个逻辑环，把张量切成 $N$ 块（每块 $M/N$）：
  1. **Reduce-Scatter 阶段**（$N-1$ 步）：每张卡把一块发给下游、接收上游发来的块并累加；$N-1$ 步后，每张卡上都有 1 块完整归约好的结果。
  2. **All-Gather 阶段**（$N-1$ 步）：每张卡把自己那块完整结果沿环接力传给其他所有卡；$N-1$ 步后，所有卡都拿齐完整结果。
  - **单卡总收发量**：$2 \times \frac{N-1}{N} \times M \approx 2M$，**几乎与卡数 $N$ 无关**！这就是 Ring 在大消息下能吃满链路带宽的根本原因。
- **Tree All-Reduce（延迟最优）**：Ring 的步数是 $2(N-1)$，当集群扩展到上千张卡且消息很小时，光延迟就把时间吃光了。Tree 算法把通信步数降到 $O(\log N)$，非常适合小消息和超大集群。实际中 NCCL 会按消息大小和拓扑自动在 Ring、Tree、NVLS（NVSwitch 硬件多播）之间切换。

<!--lab:infra-ring-->

### 10.2 拓扑感知：把高频通信留在节点内

一台典型 8 卡训练服务器的互联带宽差距极其悬殊：

| 链路层级 | 典型带宽（单向/双向） | 适合放置的通信 |
|---|---|---|
| 机内 NVLink / NVSwitch | 300 ~ 900 GB/s | **TP**、机内 All-Reduce / All-to-All |
| 机内 PCIe Gen4/Gen5 | 32 ~ 128 GB/s | 主机内存 H2D/D2H、无 NVLink 卡间通信 |
| 机间 IB / RoCE（8×400G） | 400 GB/s 聚合（50 GB/s/卡） | **DP / FSDP / PP** 跨机通信 |
| 普通万兆以太网（10/25G） | 1.25 ~ 3.1 GB/s | 仅适合控制面、监控和拉取镜像 |

如果 Rank 映射排反了——例如把每层都要通信的 TP 组跨机器排布，而把通信频率低的 DP 组留在机内——跨机网卡会立刻被打爆，整体吞吐掉几倍。此外还要关注 **GPU—NIC 亲和性（Rail-Optimized 拓扑）** 和 **NUMA 绑定**，避免 GPU 经由跨 CPU Socket 的 UPI/QPI 总线去访问远端网卡。

<!--lab:infra-fabric-->

### 10.3 NCCL 排障清单

遇到分布式训练 **Hang（卡死）** 或 `NCCL Watchdog Timeout` 时，按以下顺序排查：

1. **看所有 Rank 日志，不要只看 Rank 0**：常见假象是 Rank 0 报 NCCL timeout，真正原因往往是 Rank 5 早就 OOM 或抛 Python 异常退出了，其余 Rank 一直在傻等它。
2. **查 Collective 调用顺序不一致**：比如 `if loss > threshold:` 分支里写了 `dist.all_reduce`，导致部分 Rank 进了分支、部分没进，直接死锁。
3. **打开诊断环境变量**：
   ```bash
   export NCCL_DEBUG=INFO
   export NCCL_DEBUG_SUBSYS=INIT,NET
   export TORCH_DISTRIBUTED_DEBUG=DETAIL
   export TORCH_NCCL_ASYNC_ERROR_HANDLING=1
   ```
   检查日志里是否真的走了 `IB/RoCE`（而不是静默回退到慢速 `Socket`）、选中的网卡 `NCCL_SOCKET_IFNAME` 是否正确。
4. **用最小基准排除硬件问题**：先跑 `nccl-tests` 里的 `all_reduce_perf` 测双机/多机实测带宽（BusBW），对比理论带宽，确认网络和驱动没问题再查业务代码。

---

## 11. 数据流水线与存储

在大规模训练中，“数据喂不饱 GPU”是最常见也最隐蔽的算力浪费。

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

生产数据集必须固化**元数据清单（Manifest）**：数据来源、时间范围、过滤规则、Tokenizer 版本、样本总数、文件列表和校验 Hash。否则模型效果下降或遇到合规删数请求时，根本无法溯源。

### 11.2 小文件问题与 Sharding（分片）

对象存储和分布式文件系统对“1000 万个 50 KB 的小文件”极其不友好：元数据查询、建连和随机 I/O 会吃光吞吐。标准解法是**打包成连续大文件（Shard）**，常用格式：
- **文本/表格**：Apache Parquet、Arrow、预分词后的 `.bin/.idx`（如 Megatron mmap 格式）；
- **多模态（图文/音视频）**：WebDataset（`.tar`）、MosaicML MDS、Lance、TFRecord。

> **Shard 大小的权衡**：Shard 太小（几 MB），对象存储请求数过多、元数据开销大；Shard 太大（几十 GB），如果分片总数小于总 Worker 数（例如只有 4 个 Shard 却开了 8 个并发读取进程），部分 Worker 会直接无活可干，且打乱粒度和断点恢复变粗糙。工程上通常把单 Shard 控制在 **100 MB ~ 1 GB**，并保证 Shard 总数是总读取 Worker 数的数倍。

<!--lab:infra-shards-->

### 11.3 Streaming（流式读取）与分层 Shuffle

当数据集达到几十 TB、本地磁盘装不下时，必须从对象存储边下边训（Streaming）。全量全局 Shuffle 代价太高，工程上普遍采用**两级 Shuffle**：
1. **Shard 级打乱**：每个 Epoch 根据 `(seed, epoch)` 打乱所有 Shard 的读取顺序，并按 Rank 互不重叠地分配 Shard。
2. **Buffer 级打乱**：每个 Worker 维护一个有限大小的内存缓冲区（Shuffle Buffer），读满后随机弹出样本。

> **常见坑**：如果原始数据是按类别连续排列的（比如先 10 万张猫、再 10 万张狗），而 Shuffle Buffer 只有几百条，局部打乱根本混不开相邻同类样本，会导致训练梯度剧烈震荡。务必在**离线打包 Shard 时先做一次全局打散**，再在训练时做两级 Shuffle。

<!--lab:infra-shuffle-->

### 11.4 数据质量监控与 Feature Store 边界

- **训练数据质量红线**：监控空文本率、长度分布（超长截断/Padding 占比）、重复率、损坏文件率、Tokenizer 未知词比例。很多莫名其妙的 Loss Spike 或 `NaN` 追到最后都是某条脏数据导致的。
- **Feature Store 的适用边界**：在推荐、风控、广告等传统结构化 ML 中，Feature Store 至关重要——它统一离线训练和在线推理的特征计算，并通过 **Point-in-Time Join** 防止把未来信息泄漏进历史训练样本（避免训练-服务偏差）。而大语言模型预训练/微调主要面向非结构化语料和 Prompt，通常直接用版本化语料流水线即可，不必强行套传统 Feature Store。

---

## 12. 实验追踪、模型注册与 MLOps

没有工程化管理的训练很快就会演变成“桌上堆着 `model_v3_final_really_final.pt`，没人知道它是用哪份数据、哪个 Commit 训出来的”。

### 12.1 可复现实验与数据血缘（Lineage）

一次可复现的训练 Run 必须自动记录六要素：
1. **代码**：Git Commit Hash + 是否有未提交的 Dirty Diff；
2. **数据**：数据集版本 ID / Manifest Hash + 切分方式；
3. **配置**：完整超参数、并行拓扑、随机种子；
4. **环境**：容器镜像 Digest（不要只写 `latest`）、PyTorch/CUDA 版本；
5. **过程指标**：Loss、学习率、吞吐（tokens/s）、验证集指标曲线；
6. **产物（Artifacts）**：Checkpoint 路径、Tokenizer、离线评测报告。

把“原始数据 → 预处理脚本 → 训练镜像 → 模型权重 → 评测报告”连成有向无环图（**血缘图**），当上游任意一环变更（比如换了分词器或修了数据清洗 Bug）时，系统能精确算出下游哪些节点失效需要重跑、哪些可以复用缓存。

<!--lab:infra-lineage-->

### 12.2 模型注册表（Model Registry）

“把 `.pt` 传到 S3”不等于模型注册。Model Registry 的核心价值是**把模型变成可治理的发布制品**：
- 绑定来源 Run ID、训练数据快照和代码 Commit；
- 记录输入输出 Schema、Tokenizer/预处理版本和离线评测分数；
- 管理生命周期阶段或别名（如 `Staging`、`Champion`、`Challenger`、`Archived`）；
- 作为上线门禁的唯一入口，并记录每次线上部署与回滚历史。

### 12.3 训练流水线编排与 MLflow 示例

生产训练流水线通常由 **Argo Workflows / Kubeflow Pipelines / Airflow** 按 DAG 编排：

```mermaid
flowchart LR
    A["数据校验"] --> B["预处理 / 分片"]
    B --> C["多卡训练"]
    C --> D["离线评测门禁"]
    D --> E["模型注册"]
    E --> F["灰度发布"]
```

流水线节点必须满足**幂等性**（任务失败重试不会重复注册两个版本或覆盖线上最优模型），且节点间只传对象存储路径/元数据，不把大文件塞进调度器数据库。

下面是用 MLflow 记录一次实验并关联制品的最小骨架：

```python
import mlflow

mlflow.set_tracking_uri("http://mlflow.internal:5000")
mlflow.set_experiment("ticket-classifier-v2")

with mlflow.start_run(run_name="lr1e-4-bs64"):
    mlflow.log_params({"lr": 1e-4, "batch_size": 64, "dataset_ver": "2026-07-v3"})
    for epoch in range(num_epochs):
        train_loss, val_f1 = train_and_eval(epoch)
        mlflow.log_metrics({"train_loss": train_loss, "val_f1": val_f1}, step=epoch)
    mlflow.log_artifact("eval_report.json")
    mlflow.pytorch.log_model(model, artifact_path="model")
```

---

## 13. 模型推理基础

训练追求的是“在可接受时间内吞掉尽量多样本”，而在线推理要同时守住三个相互拉扯的指标：**低延迟（用户体验）、高吞吐（单卡性价比）、高可用（稳态与突发不雪崩）**。

### 13.1 延迟、吞吐与分位数

- **Latency（延迟）**：单个请求从发出到拿到完整结果的耗时，可拆为 `网络耗时 + Queue Time（排队） + Service Time（实际计算）`。
- **P50 / P95 / P99**：中位数与尾延迟。平均值很容易掩盖长尾抖动——99% 的用户很快，但 1% 的请求卡了 5 秒，在大流量下每分钟都有大量用户超时。
- **Throughput（吞吐）**：单位时间处理的请求数（QPS/RPS）或 Token 数（tokens/s）。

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

### 13.4 通用模型推理优化清单

1. **推理模式必开**：`model.eval()` + `with torch.inference_mode():`（比 `no_grad()` 更彻底，关闭视图追踪和版本计数）。
2. **图优化与编译**：`torch.compile`、导出 ONNX 后用 **ONNX Runtime** 或 **TensorRT** 做常量折叠、算子融合和针对目标 GPU 的 Kernel 自动调优。
3. **半精度与量化**：FP16/BF16 几乎无损提速，INT8/FP8 进一步降显存和带宽占用（上线前必须重新校验精度和边界样本）。
4. **减少小开销**：使用 **CUDA Graph** 捕获固定 Shape 的整段计算图，消除频繁的 CPU Kernel Launch 开销；把预处理（Resize/Tokenize）放到独立 CPU 线程池与 GPU 计算流水线并行。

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

把一个模型引擎（如 vLLM）封装成生产可用的高并发线上服务，核心是做好**分层解耦、背压限流、智能扩缩容和多模型治理**。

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

### 15.1 API 网关与模型 Worker 分离

- **API Gateway**：纯 CPU 服务，负责鉴权、租户配额（RPM/TPM）、Prompt 长度校验、审计日志、流式 SSE 转发。
- **Router / Scheduler**：感知各 Worker 的实时排队长度和 **Prefix Cache 命中亲和性**（把同一会话或相同前缀的请求尽量路由到同一台 Worker，大幅提升缓存命中率）。
- **Model Worker**：只专心跑 GPU 计算与 KV Cache 管理，不掺杂业务逻辑。

### 15.2 背压（Backpressure）与过载保护

当突发流量超过集群吞吐上限时，**最致命的做法是把所有请求无限放进队列**——这会导致内存持续暴涨、排队时间拉长到几十秒，客户端早就超时重试，结果 GPU 还在拼命算一堆已经没人要的“僵尸请求”，引发雪崩。

正确的过载保护四件套：
1. **有界队列 + 快速失败**：队列满或预估等待超过阈值时，立即返回 `429 Too Many Requests` 或 `503`，保护已接纳请求的 SLO；
2. **客户端取消联动（Request Cancellation）**：客户端断开 SSE 连接时，Worker 必须立刻中止该序列的 Decode 并回收其 KV Block；
3. **分级降级**：高优先级请求插队或保底，低优先级走降级小模型；
4. **重试预算**：客户端必须带指数退避 + 抖动（Jitter）和总重试上限。

<!--lab:infra-queue-->

### 15.3 自动扩缩容与冷启动治理

GPU 推理扩容不像普通无状态微服务那样 2 秒拉起——拉取 15 GB 容器镜像、从对象存储加载几十 GB 模型权重到显存、做 CUDA Graph 预热，**整个冷启动动辄 1 ~ 5 分钟**。

- **别只看 GPU 利用率做 HPA**：等 GPU-Util 涨到 90% 再触发扩容早就晚了。更灵敏的指标是：**排队请求数 / 队列等待时间、KV Cache 使用率、运行中并发 Token 数、TTFT P95**。
- **缩短冷启动的工程手段**：
  - 保留最小热备副本兜底突发流量；
  - 权重从镜像剥离，改用本地 NVMe 缓存 / 并行文件系统 / P2P 分发（如 Dragonfly）或内存快照加速加载；
  - 按周期性业务波峰做**定时预扩容（Scheduled Scaling）**。

<!--lab:infra-autoscale-->

### 15.4 多模型服务与主流推理栈选型

当平台要托管几十个甚至上百个模型时，常用四种部署形态：
- **独占 Worker**：核心大模型专用，性能隔离最好；
- **动态加载 / 卸载（Model Mesh）**：长尾低频模型按需从对象存储/主机内存换入显存，省卡但有换入冷启动；
- **多 LoRA 共置（Multi-LoRA）**：多个微调任务共享同一份 Base Model 权重，显存里动态切换几 MB 大小的 LoRA Adapter（vLLM / S-LoRA 原生支持），成本降一个数量级。

| 推理组件 | 核心定位 | 最擅长场景 |
|---|---|---|
| **vLLM** | 开源 LLM 推理引擎 | 通用大模型高吞吐服务、PagedAttention、多 LoRA、生态最广 |
| **SGLang** | 高性能 LLM/多模态推理引擎 | 复杂 Agent/多轮前缀复用（RadixAttention）、结构化输出加速 |
| **TensorRT-LLM** | NVIDIA 极致优化推理库 | 对单卡极限延迟和 FP8/FP4 硬件性能要求最高的场景 |
| **Triton Inference Server** | 多框架通用推理服务器 | CV/语音/推荐/多模型 DAG 编排、动态批处理、异构模型统一托管 |
| **Ray Serve / KServe** | 分布式编排与 K8s 原生 Serving | 多阶段 Pipeline（检索+重排+生成）、灰度发布、自定义扩缩容 |

> 它们往往**分层协作**而非互斥：上层用 KServe 或 Ray Serve 做网关、编排与灰度，底层 Worker 跑 vLLM / SGLang / Triton。

---

## 16. Docker、Kubernetes 与 GPU 调度

### 16.1 GPU 容器与镜像最佳实践

容器用 Linux Namespace 做视图隔离、cgroup 做资源配额，**共享宿主机内核**。GPU 容器要跑起来，宿主机需要安装 **NVIDIA Driver + NVIDIA Container Toolkit**，由运行时把宿主机驱动库和 `/dev/nvidia*` 设备节点挂载进容器。

生产镜像规范：
- 固定基础镜像（带精确 CUDA/cuDNN 版本号）和 Python 依赖锁文件；
- 多阶段构建瘦身，**不要把几十 GB 模型权重打进镜像**（改由 PVC / 对象存储挂载）；
- 非 Root 运行，严禁把 AK/SK 等 Secret 写死在 Dockerfile 中；
- 扫描漏洞、生成 SBOM 并启用镜像签名。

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

### 16.3 Gang Scheduling（成组调度）与碎片治理

默认 K8s Scheduler 是**逐 Pod 调度**的，这对分布式训练是灾难：
- 假设集群还剩 6 张空卡，同时来了任务 A（要 4 卡）和任务 B（要 4 卡）；
- 默认调度器可能给 A 分了 3 卡、给 B 分了 3 卡，结果两家都缺 1 卡谁也启动不了，**死锁并白白占着 6 张昂贵的 GPU**！

解法是引入面向 AI 批处理的调度器（**Volcano / Kueue / YuniKorn** 或传统 HPC 集群的 **Slurm**），提供：
- **Gang Scheduling（All-or-Nothing）**：要么一次性把某个分布式作业所需的全部 Worker Pod 同时调度成功，要么一个都不占；
- **队列、优先级与抢占（Preemption）**：高优在线推理或核心训练可抢占低优离线实验（触发 SIGTERM 保存 Checkpoint）；
- **Bin Packing（装箱）与拓扑感知**：尽量把小任务紧凑塞进同一台机器，给需要 8 卡整机的大任务留出完整空闲节点，同时优先把多卡任务调度到具备 NVLink / 同交换机域的节点上。

<!--lab:infra-gang-->

### 16.4 GPU 共享与隔离方案对比

对于小模型推理、开发机（Notebook）或测试环境，整卡独占利用率太低，可选以下共享方案：

| 方案 | 算力隔离 | 显存隔离 | 特点与适用场景 |
|---|---|---|---|
| **整卡独占** | 完全隔离 | 完全隔离 | 大模型训练与核心在线推理首选 |
| **MIG（Multi-Instance GPU）** | 硬件级强隔离 | 硬件级强隔离 | A100/H100 等支持，把 1 张大卡硬切成最多 7 个独立小卡，适合多租户小模型推理 |
| **Time-Slicing（时间片轮转）** | 弱（易互相抢占抖动） | **无**（容易互相挤爆 OOM） | 配置最简单，适合开发测试机、低频实验 |
| **MPS（Multi-Process Service）** | 较弱（共享 SM 并行执行） | 较弱（可设显存配额） | 多进程真正并行吃满 SM，比 Time-Slicing 延迟更低，适合同信任域多模型共置 |

---

## 17. 可观测性与故障排查

没有可观测性的集群，出了故障只能靠重启碰运气。可观测性由三根支柱构成：**Metrics（聚合指标，看趋势和告警）、Logs（离散事件，看报错现场）、Traces（分布式链路，看跨服务耗时）**，工程上通常用 **Prometheus + Grafana + OpenTelemetry + DCGM Exporter** 落地。

### 17.1 AI Infra 五层核心指标体系

| 层次 | 关键指标 | 发现什么问题 |
|---|---|---|
| **硬件层（DCGM）** | SM 利用率、Tensor Core 活跃度、显存占用、温度、功耗、**Xid / ECC 错误**、NVLink/IB 带宽 | 硬件故障、过热降频、静默内存损坏 |
| **训练层** | Loss、Grad Norm、Step Time 拆解（Data / Forward / Backward / Comm / Save）、MFU、tokens/s | Loss Spike、数据饥饿、通信劣化、慢节点 |
| **推理层** | QPS、TTFT/TPOT（P50/P95/P99）、队列长度、KV Cache 使用率、Prefix Cache 命中率、被拒请求数 | 排队雪崩、长上下文挤爆缓存、冷启动抖动 |
| **系统层** | CPU、RSS 内存、`/dev/shm`、磁盘 I/O、TCP 重传、Pod 重启次数与 OOMKilled | 宿主机资源争抢、容器配置不当 |
| **业务/质量层** | 拒答率、空输出率、JSON 格式合规率、输入分布漂移、抽检准确率 | 模型静默退化、分词器错配、上游脏流量 |

### 17.2 SLI、SLO 与错误预算（Error Budget）

- **SLI（指标）**：真实观测值，例如“每 5 分钟内，TTFT ≤ 800 ms 且正常完成的请求占比”。
- **SLO（目标）**：对业务承诺的底线，例如“30 天内 SLI ≥ 99.9%”。
- **错误预算**：$1 - 99.9\% = 0.1\%$（30 天约 43 分钟的等效完全不可用额度）。

> **告警原则**：按“**用户受影响程度（SLO 燃烧率）**”告警，而不是按“CPU > 80%”告警。一次 10 分钟内把 50% 请求打挂的短时事故，瞬间就能烧掉几天甚至整月的错误预算。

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

### 17.4 两个高频排障剧本

#### 剧本 A：分布式训练突然变慢或 Hang 住
1. **定时间点与最早异常 Rank**：拉取全量 Rank 日志，按时间戳排序，找到第一个报 OOM/异常/超时的 Rank。
2. **查硬件与网络**：看 DCGM 监控有没有某张卡报 `Xid` 错误、ECC 不可纠错、温度撞墙降频或 IB 端口丢包。
3. **对齐 Step Timeline**：对比各 Rank 的 `data_time`、`compute_time`、`comm_time`，找出 Straggler。
4. **最小复现隔离**：用 `nccl-tests` 验证集群通信基线，区分是集群硬件/网络问题还是训练脚本 Bug。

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
- **TTFT 涨但 TPOT 稳**：上游突然涌入大批超长 Prompt，或 Prefix Cache 命中率骤降（检查是否改动了 System Prompt 动态时间戳！）。
- **TPOT 整体变慢**：并发 Batch 过大、某张卡降频、跨卡 TP 网络抖动，或未开 Chunked Prefill 导致长 Prefill 阻塞 Decode。

---

## 18. 可靠性、安全与多租户

### 18.1 Checkpoint 策略与故障恢复权衡

在大规模训练中，Checkpoint 频率是一道经典的数学权衡：
- **存得太密**：每次保存都会占用 I/O 和同步开销，拉低有效训练时间；
- **存得太疏**：一旦机器故障，自上次保存以来的几个小时算力全部白费。

**工程最佳实践**：
1. **分片并行写（Distributed Checkpointing）**：FSDP/DeepSpeed 各 Rank 并行把自己的分片写入本地 NVMe 或并行文件系统，**绝不要把 70B 参数全聚到 Rank 0 再写**（必爆 CPU 内存）。
2. **异步落盘（Async Checkpoint）**：先在几秒内把显存状态拷贝到主机内存（Pinned RAM），训练立刻继续，由后台线程慢慢把主机内存里的快照刷到对象存储。
3. **定期做恢复演练**：文件存在不代表能恢复！每次大训前必须真正杀掉进程、从 Checkpoint 拉起并核对 Loss 曲线和 DataLoader 消费进度是否无缝衔接。

<!--lab:infra-restore-->

防半成品损坏的**原子 Checkpoint 写入**最小模板（先写临时文件 + `fsync`，再原子 `os.replace`）：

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
- **权重格式安全**：PyTorch 传统的 `.pt/.bin` 基于 Python `pickle`，反序列化时可执行任意恶意代码。生产环境应统一使用 **`safetensors`** 格式存储和加载权重，配合哈希校验与制品签名。
- **推理安全**：入口做内容审核、速率限制和输出长度封顶，防止超长输出攻击耗尽 GPU 资源。

### 18.4 灰度发布（Canary）与发布门禁

新模型上线不能一把切 100% 流量，通常按 `Shadow（影子流量对比，不影响用户）→ Canary（1% → 5% → 20% → 100%）` 渐进推进。

> **灰度监控大坑**：如果新版本只接了 **1% 流量**，即便新版 50% 的请求都报错，全站整体错误率也只涨了 0.5%，看全站大盘均值根本发现不了！**灰度门禁必须按版本标签（`version=canary` vs `version=stable`）分桶单独统计错误率、TTFT/TPOT 和质量指标**，并且回滚时必须把“模型权重 + Tokenizer + Prompt 模板 + 推理参数”打包一起回滚。

<!--lab:infra-canary-->

---

## 19. 成本与容量规划

AI Infra 工程师的终极竞争力之一，是把技术指标翻译成**单次训练总价**和**每百万 Token 成本**。

### 19.1 训练成本与 MFU

$$\text{训练总成本} \approx \text{GPU 单价/时} \times \text{GPU 数} \times \text{总墙钟时间} + \text{存储与网络开销}$$

评估集群是不是在白烧钱，看 **MFU（Model FLOPs Utilization）**：
$$\text{MFU} = \frac{\text{实际每秒有效模型计算量}}{\text{硬件理论峰值算力}}$$
对于稠密 Transformer 模型，经典近似公式为 **每训练 1 个 Token 约需 $6\Phi$ 次浮点运算**（前向 $2\Phi$ + 反向 $4\Phi$，其中 $\Phi$ 为参数量）。
- **心算示例**：用 8 张峰值 300 TFLOP/s（集群总峰值 2,400 TFLOP/s）的卡训练 7B 模型，若实测吞吐为 **20,000 tokens/s**：
  $$\text{实际有效算力} \approx 6 \times 7 \times 10^9 \times 20{,}000 = 840\text{ TFLOP/s}$$
  $$\text{MFU} = \frac{840}{2400} = \mathbf{35\%}$$
  （大模型训练能做到 35% ~ 50%+ 的 MFU 通常已经很优秀；如果只有 10%，说明存在严重的数据/通信/显存瓶颈。）

### 19.2 推理容量规划五步法

千万不要拍脑袋估算需要多少张推理卡，标准容量规划分五步：
1. **采集真实流量画像**：输入/输出 Token 长度分布（P50/P95/P99）、峰值 QPS、目标 SLO（如 TTFT ≤ 800 ms, TPOT ≤ 50 ms）。
2. **目标硬件实测单副本拐点**：在真实卡上用压测工具（如 `vllm bench serve`）逐步加并发，画出 `QPS vs TTFT/TPOT` 曲线，找出**刚好守住 SLO 的最大稳态并发/QPS**（记为 $Q_{\text{safe}}$）。
3. **计算基础副本数**：$N_{\text{base}} = \lceil Q_{\text{peak}} / Q_{\text{safe}} \rceil$。
4. **叠加冗余与故障余量**：按目标负载水位（如 70% 留出突发缓冲）和 **$N+1$ / 跨可用区容灾**向上取整。注意副本数只能取整数，小规模服务中降低水位阈值常常带来明显的整机成本跳变。
5. **核算冷启动与扩容兜底**：确认突发增速下，现有缓冲能否撑过新副本冷启动的 2~3 分钟。

<!--lab:infra-cost-->

### 19.3 降本增效七板斧

1. **量化优先**：BF16 → FP8 / W4A16 往往能直接把显存和单 Token 成本砍半。
2. **模型路由（Model Routing）**：简单分类/改写/闲聊走 7B 小模型，只有复杂推理才路由给 70B+ 大模型，综合成本可降 50%~80%。
3. **Prefix Caching + 语义缓存**：高频系统提示词、RAG 公共文档和重复问答直接命中缓存。
4. **Spot / 抢占式实例 + 异步 Checkpoint**：离线训练和批量推理用 Spot 卡可省 60%~70% 算力费。
5. **推理引擎升级**：切到 Continuous Batching + PagedAttention + Chunked Prefill，通常比朴素实现提升数倍有效吞吐。
6. **潮汐混部**：白天保在线推理峰值，夜间把空闲推理卡自动借给离线批量推理或微调训练。
7. **FinOps 账单透明**：按业务线、模型、每百万 Token 归集成本，自动回收闲置 Notebook 和过期大 Checkpoint。

---

## 20. 常见技术栈与选型

| 层次 | 常见开源 / 主流技术 | 核心职责 |
|---|---|---|
| 深度学习框架 | PyTorch、JAX | 张量计算、自动微分、算子生态 |
| 分布式训练 | PyTorch DDP/FSDP、DeepSpeed、Megatron-LM | 数据/状态/张量/流水线/专家并行 |
| 集合通信 | NCCL、Gloo、MPI | GPU/CPU 间高速集合通信 |
| 底层算子 | CUDA、Triton、cuBLAS、FlashAttention | 高性能 GPU Kernel 编写与加速 |
| 数据处理 | Parquet、WebDataset、Ray Data、Spark | 语料清洗、分片打包与流式供数 |
| 实验与 MLOps | MLflow、Weights & Biases、Argo Workflows、Airflow | 实验追踪、血缘、DAG 编排、模型注册 |
| 推理引擎 | vLLM、SGLang、TensorRT-LLM、Triton、ONNX Runtime | 高吞吐低延迟模型执行与批处理 |
| 服务编排 | Ray Serve、KServe、Envoy/Kong | 多模型路由、网关、灰度与自动扩缩 |
| 调度与云原生 | Docker、Kubernetes、NVIDIA Device Plugin、Volcano/Kueue、Slurm | 容器化、GPU 资源分配、成组调度 |
| 可观测性 | Prometheus、Grafana、OpenTelemetry、DCGM Exporter | 指标、日志、链路追踪与告警 |

### 20.1 选型铁律

- **先定约束，再选方案**：把 SLO（尾延迟、错误率）、显存预算、团队运维能力写成硬门槛，实测淘汰不达标的候选，在达标方案里选**最简单、最便宜**的那个，而不是盲目追吞吐最高或论文最新的框架。
- **拒绝过度设计**：单机 8 卡 FSDP 能搞定的 14B 微调，别强行上 Megatron 3D 并行；普通图片分类服务用 Triton/ONNX Runtime 即可，别套 LLM 推理引擎。
- **POC 必须测全链路**：把故障恢复、监控指标接入、模型热更新和回滚演练都放进技术选型验收项。

<!--lab:infra-choose-->

---

## 21. 完整项目：从训练到推理服务

把前面 20 章串起来，看一个生产级模型平台（以图像/内容审核分类平台为例）从数据到上线的完整闭环。

### 21.1 端到端系统架构

```mermaid
flowchart TB
    OBJ["对象存储 (原始数据 / Shard / 权重)"] --> PIPE["DAG 编排 (Argo / Airflow)"]
    PIPE --> PRE["数据校验与 Sharding"]
    PRE --> TRAIN["K8s + Volcano 多卡 DDP 训练"]
    TRAIN --> EXP["MLflow 实验追踪"]
    EXP --> EVAL["离线评测与质量门禁"]
    EVAL --> REG["Model Registry (版本与血缘)"]
    REG --> SERVE["推理集群 (Triton / KServe)"]
    SERVE --> GW["API 网关 (鉴权 / 限流 / 灰度)"]
    SERVE --> OBS["Prometheus / OTel / Grafana"]
    OBS --> ALERT["SLO 告警 / 扩缩 / 一键回滚"]
```

### 21.2 十步落地流程

1. **数据冻结与分片**：校验样本格式与标签分布，按时间切分训练/验证/测试集，打包为 Shard 并在对象存储固化 Manifest 与 SHA256 校验和。
2. **单卡基线与 Profiling**：建立可复现单卡基线，用 PyTorch Profiler 确认无 DataLoader 阻塞和隐蔽同步。
3. **多卡 DDP 扩展**：用 `torchrun` + Volcano Gang Scheduling 扩到多卡，验证扩展效率、全局 Batch 与精度一致。
4. **原子 Checkpoint 与恢复演练**：定时异步落盘，刻意 kill 掉一个 Worker，验证自动拉起并从最近快照无损续训。
5. **实验追踪与离线门禁**：将代码 Commit、数据版本、镜像 Digest、指标与混淆矩阵自动写入 MLflow；在冻结测试集上检查准确率、召回率与分组公平性。
6. **模型注册**：门禁通过后注册到 Model Registry，连同预处理配置与输入输出 Schema 一起锁定版本。
7. **推理打包与离线压测**：导出优化后模型（如 ONNX/TensorRT），在目标 GPU 上压测不同 Batch 与并发下的 P95/P99 延迟和吞吐，确定安全水位与队列上限。
8. **影子与灰度发布**：先接 Shadow 流量校验输出一致性，再按 1% → 10% → 50% → 100% 灰度放量，按版本分桶监控错误率与延迟。
9. **全链路观测与告警**：接入 DCGM、服务 SLI/SLO 燃烧率告警和 Trace 链路。
10. **一键回滚演练**：在发布前演练将流量与配置原子回退到上一稳定版本，确保出事能在分钟级止血。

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
**答法**：按“先拆时间轴，再定层”回答。先用 PyTorch Profiler / Nsight 抓 3~5 步 Trace，把单步拆成 DataLoader、H2D、Forward/Backward、通信、Optimizer：
- GPU 时间轴有大段空白 → 查 DataLoader（小文件随机读、CPU 解码满、Worker 数、未开 `pin_memory`）或主循环隐蔽同步（每步 `.item()`）；
- GPU 满是碎小 Kernel → 算子融合 / `torch.compile` / 增大微批；
- 通信段拉长 → 查是否跨机走了慢速网卡、是否有慢节点（Straggler）或梯度累积未开 `no_sync()`。

### Q2：单卡 7B 模型全参微调需要多少显存？放不下怎么办？
**答法**：按 BF16 混合精度 + AdamW 的 **16 字节/参数**口算：权重 2B + 梯度 2B + FP32 主权重 4B + Adam 一阶/二阶矩 8B = **16 B/参数**，7B 静态状态就要 **~112 GB**（还不算激活值），单张 80 GB 卡装不下。解法按代价从低到高：
1. 改用 **LoRA / QLoRA**（冻结主权重，只给极少量适配器参数存优化器状态）；
2. 开启 **Gradient Checkpointing** 压低激活显存；
3. 多卡上 **FSDP / ZeRO-2 / ZeRO-3** 分片状态，或配 CPU Offload。

### Q3：DDP 为什么比 DataParallel 常用？All-Reduce 在 DDP 里干了什么？
**答法**：DDP 是一卡一进程（无 GIL 瓶颈、显存均衡、支持多机），且把梯度按 Bucket 分桶，在反向传播同时异步做 `All-Reduce` 实现计算与通信重叠。`All-Reduce` 把各卡对不同 mini-batch 算出的局部梯度求和/平均并同步回所有卡，保证每张卡用完全一致的梯度更新权重。

### Q4：FSDP / ZeRO-1/2/3 与 DDP 的本质区别？通信量增加了多少？
**答法**：DDP 每卡冗余存全量状态；ZeRO-1 切优化器状态，ZeRO-2 再切梯度，ZeRO-3/FSDP 连参数也切。由于 `All-Reduce` 通信量等价于 `Reduce-Scatter + All-Gather`，**ZeRO-1 和 ZeRO-2 相比 DDP 几乎不增加总通信量**；ZeRO-3 前向和反向各多一次参数的 `All-Gather`，总通信量约增加到 $1.5\times$，工程上靠异步预取（Prefetch）掩盖。

### Q5：TP 和 PP 分别适合放在节点内还是节点间？为什么？
**答法**：**TP 放节点内（NVLink），PP 放节点间（IB/RoCE）**。TP 每层要做两次 All-Reduce，通信高频且在计算关键路径上，跨机带宽不够会直接拖垮；PP 只在阶段边界点对点传递激活值，通信量小得多，配合 1F1B 和足够多的 Micro-batch（$m \ge 4p$）可以有效压低气泡。

### Q6：分布式训练 Hang 住了怎么排查？
**答法**：不要只看 Rank 0 的 Timeout 报错。① 拉全量 Rank 日志找最早异常退出的进程（常见某卡 OOM 或数据异常）；② 检查代码里有没有条件分支导致各 Rank 执行的 Collective 顺序不一致；③ 开 `NCCL_DEBUG=INFO` 与 `TORCH_DISTRIBUTED_DEBUG=DETAIL` 查网卡选择与通信建连；④ 检查硬件 Xid/ECC 报错与网络丢包，必要时跑 `nccl-tests` 隔离环境问题。

### Q7：为什么 LLM 推理要区分 Prefill 和 Decode？
**答法**：Prefill 并行处理整段 Prompt，是矩阵乘矩阵（GEMM），**算力受限（Compute-bound）**，决定首字延迟 **TTFT**；Decode 每步只吐 1 个 Token，需反复把全部权重和 KV Cache 从 HBM 读进来，算术强度极低，是**显存带宽受限（Memory-bound）**，决定吐字间隔 **TPOT**。

### Q8：KV Cache 显存怎么算？为什么长上下文容易 OOM？
**答法**：公式 $2 \times L \times n_{\text{kv}} \times d_h \times S \times B \times \text{bytes}$，它随并发 $B$ 和序列长度 $S$ **线性增长**。优化手段包括架构层用 **GQA/MQA** 减少 $n_{\text{kv}}$，系统层用 **PagedAttention** 消除碎片、**Prefix Caching** 复用公共前缀，以及 **FP8/INT8 KV 量化**。

### Q9：Continuous Batching 和 PagedAttention 分别解决什么问题？
**答法**：Continuous Batching 解决**静态批处理中短请求被迫等长请求结束**导致的 GPU 空转，把调度粒度细化到每次 Token 迭代；PagedAttention 借鉴操作系统分页，解决**按最大长度预分配连续 KV 显存**导致的内部浪费和外部碎片，并天然支持前缀共享。

### Q10：为什么模型量化（如 INT4）变小了，有时推理反而变慢？
**答法**：W4A16 仅权重量化的核心收益在于**减少 HBM 权重搬运量**，因此在小 Batch 的 **Memory-bound Decode** 阶段提速显著；但当 Batch 很大或进入 **Compute-bound** 阶段时，INT4 每次算之前都要额外执行**反量化（Dequantize）回 FP16**，如果硬件没有原生低精度 Tensor Core 或反量化 Kernel 开销过高，总耗时反而可能反超 FP16。因此量化后必须在目标硬件和真实并发分布下端到端压测。

<!--lab:infra-quant-->

### Q11：Kubernetes 怎么调度 GPU？为什么训练任务需要 Gang Scheduling？
**答法**：节点安装 NVIDIA 驱动和 Device Plugin，向 Kubelet 上报 `nvidia.com/gpu` 扩展资源，Pod 在 `limits` 中声明即可调度。默认 K8s 逐 Pod 调度，多机分布式任务可能只分到部分卡就死等其余卡，多个任务互相占着资源导致死锁；Gang Scheduling（如 Volcano/Kueue）保证一个作业的所有 Worker 要么同时拿到卡、要么一个都不占。

### Q12：Prometheus 为什么不能把 `user_id` / `request_id` 放进 Label？
**答法**：每种 Label 值组合都会生成一条独立时间序列。高基数 ID 会导致时间序列数量爆炸（Cardinality Explosion），撑爆 Prometheus 内存和索引。Metrics 只放低基数可枚举标签，高基数信息放 Logs 和 Traces。

### Q13：大模型推理服务如何做自动扩缩容？
**答法**：不能只盯 `GPU-Util`（滞后且失真），应综合**排队请求数、KV Cache 使用率、TTFT P95** 触发扩容；同时针对 GPU 冷启动慢（1~5 分钟），配合最小热备副本、本地缓存/P2P 加速权重加载、定时预扩容，并在入口配好有界队列和快速失败（429）防止扩容期间雪崩。

### Q14：AI Infra 最核心的工程思维是什么？
**答法**：**先正确再优化，用测量定位瓶颈（Roofline + Profiler），复杂度与规模匹配，数据/代码/模型/环境全链路可追溯，默认硬件会挂并提前演练恢复与回滚。**

---

## 23. 学习路线

### 第一阶段：单机与 GPU 性能（2~3 周）
- 扎实掌握 Linux 进程/内存/I/O/网络排查命令；
- 理解 GPU SIMT、内存层次、Roofline 模型与混合精度；
- **动手练习**：拿一个 PyTorch 训练脚本，用 PyTorch Profiler 拆出 Data / H2D / Compute / Optimizer 耗时，把显存占用和 MFU 手算一遍并与实测对齐。

### 第二阶段：分布式训练与通信（3~4 周）
- 掌握 Collective 通信原语、DDP、FSDP/ZeRO、TP/PP/EP 原理；
- 理解 Ring/Tree All-Reduce 与 NVLink/RDMA 拓扑；
- **动手练习**：用 `torchrun` 把单卡脚本扩到 2/4 卡 DDP 与 FSDP，对比强/弱扩展效率和显存变化，并刻意制造一次集体通信顺序不一致来练习排查 NCCL Hang。

### 第三阶段：大模型推理与服务化（3~4 周）
- 吃透 Prefill/Decode、KV Cache、PagedAttention、Continuous Batching、量化与推测解码；
- **动手练习**：用 vLLM 部署一个 7B/8B 开源模型，压测不同 Prompt 长度、输出长度和并发下的 TTFT、TPOT、tokens/s 和 KV Cache 水位，对比开启 Prefix Caching 和量化的变化。

### 第四阶段：云原生调度与 MLOps（2~3 周）
- 掌握 Docker GPU 镜像规范、K8s Device Plugin、Gang Scheduling、GPU 共享模式；
- 熟悉 MLflow、模型注册、Prometheus/Grafana/OpenTelemetry；
- **动手练习**：走完第 21 章的端到端项目，至少完整演练一次“训练中断从 Checkpoint 恢复”和“灰度发现指标异常后一键回滚”。

---

## 24. 一页速记

```text
【底层直觉】
- 优化先拆时间轴：Compute / Memory / I/O / Latency 四类瓶颈解法完全不同。
- Roofline：算术强度 < 硬件拐点 = 带宽受限（融合/量化/增批）；反之算力受限（Tensor Core/低精度）。
- nvidia-smi GPU-Util ≠ 算力吃满；看 MFU、SM Occupancy 与 Profiler 时间轴。

【训练与并行】
- 混合精度 AdamW 静态显存 = 16 B/参数（2B 权重 + 2B 梯度 + 12B FP32 优化器状态）。
- DDP：复制模型、切数据、Bucket 异步 All-Reduce 梯度。
- ZeRO-1/2/3 & FSDP：依次切优化器、梯度、参数；1/2 几乎不增通信，3 增至 ~1.5x。
- TP 放机内（NVLink，每层 2 次 All-Reduce）；PP 放机间（点对点，1F1B + m ≥ 4p 压气泡）。
- NCCL Hang 排障：看全量 Rank 日志 → 查 Collective 顺序 → 开 NCCL_DEBUG → 测 nccl-tests。

【大模型推理】
- Prefill = Compute-bound（看 TTFT）；Decode = Memory-bandwidth-bound（看 TPOT）。
- KV Cache = 2 × L × n_kv × d_h × S × B × bytes（GQA/PagedAttention/Prefix Cache/FP8 减压）。
- Continuous Batching 消短等长；Chunked Prefill 防长输入卡住 Decode。
- W4A16 利好小并发带宽受限，大并发反量化可能变慢；必须目标硬件实测。

【调度、观测与成本】
- K8s：NVIDIA Device Plugin 暴露 GPU；分布式训练需 Volcano/Kueue Gang Scheduling 防死锁。
- 观测：Metrics 禁放高基数 Label；按 SLO 燃烧率告警；灰度必须按版本分桶监控。
- 容灾：分片异步 Checkpoint + 原子提交 + 恢复演练；权重用 safetensors 防 pickle 注入。
- 成本：量化 + 路由 + 前缀缓存 + Spot/Checkpoint + 潮汐混部 + FinOps 归账。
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

AI Infra 的核心从来不是背下最多的框架名，而是打通一条统一的工程链路：数据是否稳定供上，GPU 是否在做有效计算，通信是否贴合硬件拓扑，训练挂了能否无损恢复，模型上线能否守住 SLO，血缘是否全程可追溯，以及整套系统能否以合理成本长期运转。

面对“慢、贵、挂、不可复现”时，能用数据和实验精准定位到具体层次，选出复杂度恰到好处的方案，并用压测和恢复演练证明它有效——这就是 AI Infra 工程师的立身之本。
