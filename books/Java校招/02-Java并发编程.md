# Java 并发编程：线程、锁、JMM 与高并发基础

> 这份笔记面向已经学完 Java 基础语法、准备校招与工程实践的后端开发者。  
> 建议版本：以 **JDK 17 / 21** 为主，涉及 JDK 8 差异与 JDK 21/24 虚拟线程演进会单独标注。  
> 阅读建议：第一次系统学习按顺序读第 2~16 章；面试前重点回看第 4~12 章（JMM、锁、并发集合、线程池、ThreadLocal）；冲刺阶段直接刷第 18 章自测题。  
> 配套边界：内核调度与 IO 多路复用在《操作系统》《计算机网络》展开，对象内存布局与 GC 在《JVM》展开，本课聚焦 Java 层的并发模型与 `java.util.concurrent`（JUC）。

## 1. 怎么用这份笔记

- **先建模型，再背 API**：第 3~5 章先把线程状态、JMM、可见性与有序性讲透，后面所有锁和并发容器都建立在这套规则上。
- **抓核心主线**：第 6~12 章是面试和线上事故最高发区，要求讲清 `synchronized` 锁机制、CAS 与原子类、AQS 的 `state` 与队列、`ConcurrentHashMap`、线程池 7 参数与执行流程、`ThreadLocal` 泄漏原因。
- **结合交互实验与本地代码**：文中嵌入的交互演示可以直接动手观察交错执行；示例代码均基于标准 JDK 17+，无第三方依赖，可直接复制到本地用 `java Xxx.java` 运行。多线程问题靠“脑补”很容易错，靠实验最可靠。
- **考前当手册查**：第 17 章汇总容量估算、反模式、排查命令和跨书实战工单，第 18 章提供 53 道高频自测题与 30 分钟速记清单。

## 目录

- [2. 学习地图：并发必考什么](#2-学习地图并发必考什么)
- [3. 线程基础：创建、状态与中断](#3-线程基础创建状态与中断)
- [4. 并发三要素与 Java 内存模型](#4-并发三要素与-java-内存模型)
- [5. volatile 深入](#5-volatile-深入)
- [6. synchronized 原理与锁升级](#6-synchronized-原理与锁升级)
- [7. CAS 与原子类](#7-cas-与原子类)
- [8. AQS 源码精读](#8-aqs-源码精读)
- [9. ReentrantLock 与锁家族](#9-reentrantlock-与锁家族)
- [10. 并发集合](#10-并发集合)
- [11. 线程池 ThreadPoolExecutor 精读](#11-线程池-threadpoolexecutor-精读)
- [12. ThreadLocal 与内存泄漏](#12-threadlocal-与内存泄漏)
- [13. 并发工具类](#13-并发工具类)
- [14. CompletableFuture 与异步编程](#14-completablefuture-与异步编程)
- [15. 死锁、活锁与饥饿](#15-死锁活锁与饥饿)
- [16. 虚拟线程与结构化并发](#16-虚拟线程与结构化并发)
- [17. 高并发实战与排查](#17-高并发实战与排查)
- [18. 高频自测题与参考资料](#18-高频自测题与参考资料)

---

## 2. 学习地图：并发必考什么

并发是校招 Java 后端区分度最高的一块：面试官考的不是死记类名，而是你能不能说清**为什么会出错、底层怎么保证正确、不同方案怎么权衡**。

### 2.1 本课程覆盖的高频考点

| 主题 | 大厂高频考点 | 面试权重 |
|---|---|---|
| 线程基础 | 创建方式、6 种状态、中断机制、`sleep` vs `wait` | ★★★ |
| JMM | 原子性/可见性/有序性、`happens-before` | ★★★★ |
| `volatile` | 语义、内存屏障、DCL 单例、与 `synchronized` 区别 | ★★★★ |
| `synchronized` | 锁对象、可重入、Monitor 与锁优化 | ★★★★★ |
| CAS | 原理、ABA 问题、原子类、`LongAdder` | ★★★★ |
| AQS | `state`、CLH 等待队列、独占/共享、`Condition` | ★★★★ |
| Lock 家族 | `ReentrantLock`、公平/非公平、读写锁、`StampedLock` | ★★★ |
| 并发集合 | `ConcurrentHashMap`、`CopyOnWrite`、`BlockingQueue` | ★★★★ |
| 线程池 | 7 个参数、执行流程、拒绝策略、优雅关闭、参数估算 | ★★★★★ |
| `ThreadLocal` | 原理、内存泄漏、线程池上下文传递 | ★★★★ |
| 并发工具类 | `CountDownLatch`、`CyclicBarrier`、`Semaphore` | ★★★ |
| 异步编程 | `CompletableFuture`、异常传播、`ForkJoinPool` | ★★★ |
| 死锁与活锁 | 四必要条件、预防与 `jstack` 排查 | ★★★★ |
| 虚拟线程 | JEP 444、M:N 调度、适用场景、Pinning 钉住问题 | ★★★★ |

### 2.2 知识体系图

```mermaid
flowchart TD
    root["Java 并发编程"] --> a["内存模型 JMM"]
    root --> b["锁与同步"]
    root --> c["JUC 容器与工具"]
    root --> d["线程池与异步"]
    root --> e["新特性与排查"]
    a --> a1["volatile / happens-before"]
    b --> b1["synchronized / Monitor"]
    b --> b2["CAS / AQS / Lock"]
    c --> c1["ConcurrentHashMap / COW"]
    c --> c2["BlockingQueue / ThreadLocal"]
    d --> d1["ThreadPoolExecutor"]
    d --> d2["CompletableFuture / ForkJoinPool"]
    e --> e1["虚拟线程 / 结构化并发"]
    e --> e2["死锁与线上排查"]
```

### 2.3 学习方法：五连问

每学一个并发组件，用五个问题过一遍，就能把零散知识点串成体系：

1. **解决什么问题**：可见性、原子性、互斥，还是并发度/资源控制？
2. **底层怎么实现**：内存屏障、CAS 指令、AQS 队列，还是锁分段？
3. **标准写法是什么**：哪些前置条件和收尾动作不能漏（如 `finally` 解锁、`while` 检查条件）？
4. **代价是什么**：CPU 自旋、上下文切换、内存占用，还是读弱一致？
5. **常见坑在哪**：什么代码“看着能跑、线上会炸”？

### 2.4 面试追问

- **问：并发编程的核心矛盾是什么？**
  - **答**：多线程同时读写同一份共享数据时，底层硬件和优化机制会制造三类问题：线程切换打断复合操作（**原子性**）、CPU 多级缓存导致修改对其他核不可见（**可见性**）、编译器与 CPU 指令重排序打破书写顺序（**有序性**）。所有并发工具都围绕这三件事展开：`volatile` 解决可见性与有序性，原子类用 CAS 解决单变量原子性，`synchronized` 和 `Lock` 三者全解决，`ThreadLocal` 则通过“不共享”绕开竞争。

## 3. 线程基础：创建、状态与中断

先搞清楚“线程怎么启动、有哪些状态、怎么安全停止”，后面的锁、队列和线程池才有落脚点。

### 3.1 创建线程的三种方式

```java
import java.util.concurrent.*;

public class ThreadCreateDemo {
    public static void main(String[] args) throws Exception {
        // 方式 1：继承 Thread（不推荐，占用继承位，任务与线程耦合）
        Thread t1 = new Thread() {
            @Override
            public void run() {
                System.out.println("extends Thread: " + getName());
            }
        };
        t1.start();

        // 方式 2：实现 Runnable（推荐，任务与线程分离）
        Thread t2 = new Thread(() -> System.out.println("Runnable: " + Thread.currentThread().getName()), "worker-1");
        t2.start();

        // 方式 3：Callable + FutureTask（可返回结果、可抛受检异常）
        FutureTask<Integer> future = new FutureTask<>(() -> 1 + 2);
        new Thread(future, "calc-1").start();
        System.out.println("Callable result = " + future.get());
    }
}
```

本质上 `Thread`、`Runnable`、`Callable` 最终都经由 `Runnable.run()` 执行，区别只在于能否返回值和抛出受检异常。生产代码不要直接 `new Thread()`，应统一交给线程池或虚拟线程执行器管理。

**易错点**：直接调用 `t.run()` 不会创建新线程，只是在当前线程里同步执行一个普通方法；同一个 `Thread` 对象只能调用一次 `start()`，重复调用会抛出 `IllegalThreadStateException`。

### 3.2 线程的六种状态

`Thread.State` 枚举定义了 Java 线程的 6 种生命周期状态：

```mermaid
flowchart TD
    NEW["NEW（新建未启动）"] -->|"start()"| RUNNABLE["RUNNABLE（运行中/就绪）"]
    RUNNABLE -->|"竞争 synchronized 锁失败"| BLOCKED["BLOCKED（阻塞等锁）"]
    RUNNABLE -->|"wait / join / LockSupport.park"| WAITING["WAITING（无限期等待）"]
    RUNNABLE -->|"sleep / wait(ms) / join(ms) / parkNanos"| TIMED["TIMED_WAITING（限期等待）"]
    BLOCKED -->|"拿到锁"| RUNNABLE
    WAITING -->|"notify / unpark / 目标线程结束"| RUNNABLE
    TIMED -->|"超时或被唤醒"| RUNNABLE
    RUNNABLE -->|"run 返回或未捕获异常"| TERMINATED["TERMINATED（已终止）"]
```

| 状态 | 进入条件 | 离开条件 |
|---|---|---|
| `NEW` | `new Thread(...)` 之后、调用 `start()` 之前 | `start()` |
| `RUNNABLE` | 调用 `start()`；从阻塞/等待被唤醒（含操作系统层的“运行中”和“就绪”） | 时间片耗尽、等锁、等待、结束 |
| `BLOCKED` | 竞争 `synchronized` 监视器锁失败 | 获得监视器锁 |
| `WAITING` | `Object.wait()`、`Thread.join()`、`LockSupport.park()` | `notify`/`notifyAll`、目标线程终止、`unpark` |
| `TIMED_WAITING` | `Thread.sleep(ms)`、`wait(ms)`、`join(ms)`、`parkNanos` | 超时到期或提前唤醒 |
| `TERMINATED` | `run()` 正常返回或抛出未捕获异常 | 不可逆 |

重点区分 `BLOCKED` 和 `WAITING`：
- 争抢 `synchronized` 失败进入 **`BLOCKED`**；
- 争抢 `ReentrantLock` 失败（底层调用 `LockSupport.park()`）进入 **`WAITING`** 或 **`TIMED_WAITING`**。

下方演示可以单步触发争锁、挂起和睡眠，观察线程状态在六个状态间的切换。

<!--lab:jc-states-->

### 3.3 中断机制：协作式取消

Java 不支持强行杀死线程（`Thread.stop()` 早已废弃，因为它会瞬间释放所有锁，把共享数据留在改了一半的损坏状态）。正确方式是**协作式中断**：外部调用 `interrupt()` 发出取消信号，目标线程在合适时机检查标志并主动收尾退出。

```java
Thread worker = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            Thread.sleep(200);
        } catch (InterruptedException e) {
            // sleep 抛出 InterruptedException 时会清除中断标志
            // 必须恢复标志，让循环条件或上层调用者感知到取消请求
            Thread.currentThread().interrupt();
            break;
        }
    }
    System.out.println("清理资源并安全退出");
}, "worker-cancel");
worker.start();
worker.interrupt();
```

常用方法对照：

| 方法 | 作用 | 是否清除中断标志 |
|---|---|---|
| `t.interrupt()` | 设置中断标志；若线程正阻塞在 `sleep`/`wait`/`join`，抛出 `InterruptedException` 并清除标志 | 抛异常时清除 |
| `t.isInterrupted()` | 查询目标线程的中断标志 | 不清除 |
| `Thread.interrupted()` | 静态方法，查询**当前线程**的中断标志并复位 | **清除** |

补充：`LockSupport.park()` 响应 `interrupt()` 时会直接返回，但**不会抛出 `InterruptedException`**，也不会清除中断标志。AQS 正是基于这一点自行决定何时向上抛异常。

下方演示对比了不同阻塞点在中断发生后谁清除了标志，以及吞掉异常与恢复标志的差异。

<!--lab:jc-interrupt-->

### 3.4 守护线程

`t.setDaemon(true)` 将线程设为守护线程（必须在 `start()` 前调用）。当进程中所有非守护线程（用户线程）都结束时，JVM 会直接退出，不会等待守护线程执行完 `finally` 块。守护线程适合做心跳、后台清理或监控，不要放必须落盘的收尾逻辑。

### 3.5 面试追问

- **问：`sleep` 和 `wait` 的区别？**
  - **答**：四个维度：① **所属类**：`sleep` 是 `Thread` 的静态方法，`wait` 是 `Object` 的实例方法；② **是否释放锁**：`sleep` 抱着锁睡觉，不释放锁；`wait` 会释放当前对象的监视器锁；③ **唤醒方式**：`sleep` 到时间自动醒，`wait` 必须由其他线程 `notify`/`notifyAll` 唤醒或等待超时；④ **调用前提**：`wait` 必须在 `synchronized` 块内调用（否则抛 `IllegalMonitorStateException`），`sleep` 随处可调。
- **问：如何安全终止一个线程？**
  - **答**：调用 `interrupt()` 发送协作中断信号，线程在循环中检查 `Thread.currentThread().isInterrupted()`，并在捕获 `InterruptedException` 后清理资源、恢复中断标志（`Thread.currentThread().interrupt()`）再退出。不要用 `Thread.stop()`，也不要在 `catch (InterruptedException e)` 里什么都不做把中断吞掉。
- **问：排查线上线程时，大量 `BLOCKED` 和大量 `WAITING` 分别说明什么？**
  - **答**：大量 `BLOCKED` 通常说明 `synchronized` 锁竞争激烈（比如锁内做了慢 IO）；大量 `WAITING` 要看栈顶方法：如果是 `LinkedBlockingQueue.take` 通常是线程池空闲等待任务，如果是 `LockSupport.park` 则可能在等 `ReentrantLock`、信号量或 `Future.get()`。

## 4. 并发三要素与 Java 内存模型

多线程程序之所以难写，是因为代码的“书写顺序”和硬件实际执行的效果之间隔着三层：线程调度、CPU 缓存和指令重排序。Java 内存模型（JMM）正是用来给跨线程读写定规矩的。

### 4.1 并发问题的三大根源

| 要素 | 底层根源 | 典型表现 | 常用解法 |
|---|---|---|---|
| **原子性** | 线程时间片切换 | `count++`（读-改-写三步）被打断，计数丢失 | `synchronized`、`Lock`、原子类（CAS） |
| **可见性** | CPU 多级缓存与写缓冲 | 线程 A 改了共享变量，线程 B 一直读到旧值 | `volatile`、`synchronized`、`Lock`、`final` |
| **有序性** | 编译器优化与 CPU 乱序执行 | DCL 单例暴露未初始化完的半成品对象 | `volatile`、`synchronized`、`final` |

### 4.2 JMM 是什么

JMM（Java Memory Model）是 Java 语言规范（JLS §17.4）定义的**抽象内存模型**，用来屏蔽 x86（强有序）与 ARM（弱有序）等不同 CPU 架构的差异，明确“一个线程的写操作在什么条件下一定对另一个线程可见”。

```text
线程 A ── 工作内存（抽象：寄存器 / CPU 缓存） ──┐
                                              ├── 主内存（共享变量所在）
线程 B ── 工作内存（抽象：寄存器 / CPU 缓存） ──┘
```

- 所有共享变量（实例字段、静态字段、数组元素）存于**主内存**；局部变量与方法参数属于线程私有的栈帧，不共享。
- 线程读写共享变量都在自己的**工作内存**中完成，跨线程通信必须经过主内存。
- 注意区分：**JMM 是并发读写规范**，不要和 **JVM 运行时数据区**（堆、虚拟机栈、方法区）混为一谈。

### 4.3 happens-before 八条规则

如果操作 A **happens-before** 操作 B，那么 JMM 保证：A 的内存修改对 B **一定可见**，且 A 在效果上排在 B 之前（不要求物理上禁止一切重排，只要求结果等价）。

1. **程序顺序规则**：同一线程内，写在前面的操作 happens-before 后面的操作（遵循 `as-if-serial`，单线程结果不变）。
2. **监视器锁规则**：对同一把锁的解锁（unlock）happens-before 后续的加锁（lock）。
3. **volatile 规则**：对一个 `volatile` 变量的写 happens-before 后续对该变量的读。
4. **线程启动规则**：主线程调用 `t.start()` 之前的操作 happens-before 新线程 `t` 内的任何操作。
5. **线程终止规则**：线程 `t` 内的所有操作 happens-before 其他线程从 `t.join()` 成功返回。
6. **中断规则**：线程 A 调用 `t.interrupt()` happens-before 线程 `t` 检测到中断（抛出 `InterruptedException` 或 `isInterrupted()` 返回 `true`）。
7. **final 规则**：对象构造器中对 `final` 字段的写入 happens-before 其他线程通过该对象引用读取该字段（前提是构造期间不把 `this` 逸出）。
8. **传递性**：若 A happens-before B 且 B happens-before C，则 A happens-before C。

利用“程序顺序 + volatile 规则 + 传递性”可以建立最经典的安全发布链：

```java
// 共享变量
int data = 0;
volatile boolean ready = false;

// 线程 A（写）
data = 42;        // (1) 普通写
ready = true;     // (2) volatile 写

// 线程 B（读）
if (ready) {      // (3) volatile 读到 true
    int v = data; // (4) 必然读到 42：因为 (1) hb (2) hb (3) hb (4)
}
```

如果把 `ready` 改成普通 `boolean`，或者把线程 A 的两行顺序对调，这条 happens-before 链就会断裂，线程 B 即使看到 `ready == true`，也可能读到 `data == 0`。

下方演示可以切换 `ready` 是否为 `volatile` 并调换写入顺序，直观检查旧值是否还能出现。

<!--lab:jc-publish-->

### 4.4 重排序与双线程读零现象

编译器和 CPU 在不改变**单线程**执行结果（`as-if-serial`）的前提下，可以把无数据依赖的语句重排序。典型反例是两个线程各自先写一个变量、再读对方写的变量：

```java
// 初始：x = 0, y = 0（均为普通 int）
// 线程 1：x = 1; r1 = y;
// 线程 2：y = 1; r2 = x;
```

直觉上至少有一个写先发生，`r1` 和 `r2` 不可能同时为 0；但在写缓冲（Store Buffer）或指令重排下，**`r1 == 0 && r2 == 0` 是完全合法的运行结果**。只有通过 `volatile` 或锁建立顺序约束，才能消除这种结果。

下方演示会枚举两个线程先写后读的全部合法交错，对比普通变量与 `volatile` 变量下是否还会同时读到 0。

<!--lab:jc-orders-->

### 4.5 面试追问

- **问：JMM 和 JVM 内存结构有什么区别？**
  - **答**：两者完全不是一个层面。JVM 内存结构讲的是虚拟机运行时如何划分内存区域（堆、栈、元空间、程序计数器）；JMM 是语言规范定义的并发访问协议，围绕主内存/工作内存抽象和 happens-before 规则，回答“多线程读写共享变量时，什么情况下保证可见和有序”。
- **问：没有同步的两个线程，为什么“跑了一万次都没错”也不能说明线程安全？**
  - **答**：并发错误依赖特定的线程交错、缓存刷新时机和 JIT 优化（如把循环里的普通变量提升到寄存器）。本地测试压力小、核数少时可能一直碰不到坏交错，但只要缺少 happens-before 边，JMM 就允许旧值或重排序发生，上线后在高并发或换 ARM 服务器时就会暴露。

## 5. volatile 深入

`volatile` 是 Java 中最轻量的同步关键字，也是面试最爱挖坑的地方——很多人误以为加上 `volatile` 就线程安全了。

### 5.1 volatile 的两条语义与一条边界

`volatile` 保证两件事：
1. **可见性**：对 `volatile` 变量的写会及时刷回主内存，后续对同一变量的读能看到最新值（且借助 happens-before 传递性，写之前的所有普通写也一并可见）。
2. **有序性**：禁止编译器和 CPU 把相关读写重排到 `volatile` 读写之外。

它**不保证原子性**：`volatile int count = 0; count++` 在字节码层面仍然是“读 `count` → 加 1 → 写回 `count`”三步。两个线程可能同时读到旧值 `0`，各自算出 `1` 再写回，导致丢掉一次自增。

```java
import java.util.concurrent.CountDownLatch;

public class VolatileNotAtomicDemo {
    private static volatile int count = 0;

    public static void main(String[] args) throws Exception {
        int threads = 10;
        CountDownLatch done = new CountDownLatch(threads);
        for (int i = 0; i < threads; i++) {
            new Thread(() -> {
                for (int j = 0; j < 10_000; j++) {
                    count++; // 非原子：读-改-写三步可被打断
                }
                done.countDown();
            }).start();
        }
        done.await();
        System.out.println("预期 100000，实际 = " + count); // 通常小于 100000
    }
}
```

下方演示把两个线程的 `count++` 拆成“读 → 加一 → 写回”，可以一步步看到一次自增是怎么凭空消失的。

<!--lab:jc-increment-->

### 5.2 内存屏障与底层实现

JVM 通过在指令流中插入**内存屏障（Memory Barrier）**来落实 `volatile` 的语义（保守策略如下）：

| 操作 | 前置屏障 | 后置屏障 | 作用 |
|---|---|---|---|
| `volatile` 写 | `StoreStore` | `StoreLoad` | 写前的所有普通写先落定；写后刷出结果，阻止后续读/写越过 |
| `volatile` 读 | 无 | `LoadLoad` + `LoadStore` | 读后的普通读/写不能重排到 `volatile` 读之前 |

硬件差异：
- 在 **x86（TSO 强有序架构）** 上，普通读本身已有 acquire 语义，`volatile` 读几乎零额外指令；`volatile` 写通常编译为带 `lock` 前缀的指令（如 `lock addl $0, 0(%rsp)`），触发写缓冲刷新并通过缓存一致性协议（如 MESI）让其他核的对应缓存行失效。
- 在 **ARM（弱有序架构）** 上，读写都需要显式屏障指令（如 `ldar` / `stlr`）。

**纠偏**：不要说“`volatile` 禁用了 CPU 缓存”——CPU 仍然使用缓存，只是通过内存屏障和缓存一致性协议保证跨核可见。

### 5.3 典型应用场景

**场景一：状态开关（单次写、多处读）**

```java
private volatile boolean running = true;

public void runLoop() {
    while (running) {
        doWork();
    }
}

public void stop() {
    running = false; // 不依赖旧值，单次写天然原子，volatile 保证及时可见
}
```

**场景二：双重检查锁（DCL）单例**

```java
public class Singleton {
    private static volatile Singleton instance; // 必须加 volatile

    private Singleton() {}

    public static Singleton getInstance() {
        if (instance == null) {                // 第一次检查：避免每次加锁
            synchronized (Singleton.class) {
                if (instance == null) {        // 第二次检查：防止重复创建
                    instance = new Singleton();
                }
            }
        }
        return instance;
    }
}
```

为什么 `instance` 必须加 `volatile`？`new Singleton()` 在底层分三步：① 分配内存；② 初始化对象字段；③ 把引用赋给 `instance`。没有 `volatile` 时，② 和 ③ 可能被重排为 ①→③→②，导致另一个线程在第一次判空时看到 `instance != null`，拿到一个字段尚未初始化的**半成品对象**。加上 `volatile` 后的 `StoreStore` 屏障会禁止这种重排。

工程上如果不需要传参，**静态内部类**或**枚举单例**比手写 DCL 更简洁且天然线程安全。

### 5.4 volatile 与 synchronized 对比

| 对比项 | `volatile` | `synchronized` |
|---|---|---|
| 可见性 | 保证 | 保证 |
| 有序性 | 禁止重排序 | 保证（互斥串行） |
| 原子性 | **不保证**复合操作 | 保证（整个临界区） |
| 是否阻塞 | 否 | 竞争激烈时可能阻塞 |
| 适用范围 | 只能修饰变量 | 修饰方法或代码块 |
| 典型场景 | 状态标志、DCL 发布、一写多读 | 复合读写、多变量不变量保护 |

### 5.5 面试追问

- **问：什么时候可以用 `volatile` 替代锁？**
  - **答**：同时满足两个条件时才行：① 对变量的写操作**不依赖当前值**（如直接赋 `true`/`false` 或发布不可变对象引用），或只有一个线程写；② 该变量不与其他状态变量共同参与不变式约束。只要涉及“先读再改写”（如 `i++`、`if (x == 0) x = 1`），就不能只用 `volatile`，必须上原子类或锁。

## 6. synchronized 原理与锁升级

`synchronized` 是 Java 语言内置的互斥锁，也是面试必考的重头戏。要从**锁对象、可重入、Monitor 与 `wait/notify`、HotSpot 锁优化**四个层面讲清楚。

### 6.1 三种写法与锁对象

```java
public class SyncTargetDemo {
    private final Object lock = new Object();

    // 1. 实例方法：锁的是当前实例 this
    public synchronized void instanceMethod() {}

    // 2. 静态方法：锁的是 SyncTargetDemo.class 对象
    public static synchronized void staticMethod() {}

    // 3. 同步代码块：锁的是括号里的指定对象（推荐，锁粒度最小）
    public void blockMethod() {
        synchronized (lock) {
            // 临界区
        }
    }
}
```

三条核心认知：
1. **锁的是对象，不是代码**：两个线程只有竞争**同一个锁对象**才会互斥。不同实例调用 `instanceMethod()` 互不阻塞；同一个类的 `instanceMethod()` 和 `staticMethod()` 也互不阻塞（一个锁 `this`，一个锁 `Class`）。
2. **锁对象要私有且 `final`**：不要锁字符串常量（可能全局复用）、基本类型包装类（如 `Integer` 缓存池）或可变引用（引用被改掉后新老线程锁的不是同一个对象）。
3. **可重入**：同一线程再次进入自己已持有的锁时，Monitor 的重入计数 `+1`，退出时 `-1`，减到 `0` 才真正释放。因此同步方法可以安全调用同一个对象上的另一个同步方法，不会自己锁死自己。

### 6.2 Monitor 与 wait/notify 机制

在字节码层面，同步代码块由 `monitorenter` 和 `monitorexit`（编译器自动在正常与异常路径都生成退出指令）实现；同步方法则在方法标志位打上 `ACC_SYNCHRONIZED`。每个 Java 对象在竞争激烈时都会关联一个 **ObjectMonitor**（包含 `_owner` 持有者、`_recursions` 重入次数、`_EntryList` 抢锁阻塞队列、`_WaitSet` 等待队列）。

```java
synchronized (lock) {
    while (!condition) {  // 必须用 while，防止虚假唤醒或条件被其他线程抢先改回
        lock.wait();      // 释放 lock，当前线程进入 WaitSet（WAITING）
    }
    consume();
    lock.notifyAll();     // 将 WaitSet 线程移回 EntryList；注意 notify 不立即释放锁
} // 退出同步块时才真正释放锁
```

**为什么 `wait`/`notify` 必须放在 `synchronized` 里？**
除了规范强制（否则抛 `IllegalMonitorStateException`），核心是防止**丢失唤醒（Lost Wakeup）**：如果“检查条件”和“进入等待”不是原子的，消费者刚看到队列为空、还没来得及 `wait()`，生产者就塞入数据并调用了 `notify()`，结果这次唤醒打空，消费者随后永久睡死。锁把“检查 + 等待”与“修改 + 唤醒”互斥开来，消除了这个时间窗。

下方演示可以单步让线程甲等待、线程乙通知，观察乙退出同步块之前甲能否拿到锁并返回。

<!--lab:jc-monitor-->

### 6.3 锁升级：经典路径与现代 JDK 边界

JDK 6 为了降低 `synchronized` 开销，在 HotSpot 中引入了分阶段锁优化（基于对象头 Mark Word 的状态位）：

```mermaid
flowchart LR
    A["无锁"] -->|"早期 JDK：首个线程进入"| B["偏向锁（JDK 15 起默认禁用）"]
    B -->|"出现其他线程竞争"| C["轻量级锁（栈帧锁记录 + CAS）"]
    C -->|"竞争失败/自旋受限"| D["重量级锁（ObjectMonitor 阻塞）"]
    C -->|"释放"| E["无锁"]
    D -->|"释放"| E
```

- **偏向锁（历史优化）**：假设锁几乎总由同一线程获取，只在对象头写入线程 ID，省掉 CAS。但现代并发程序里锁撤销（Stop-The-World 安全点开销）的成本往往大于收益，因此 **[JEP 374](https://openjdk.org/jeps/374) 自 JDK 15 起默认禁用偏向锁**，后续版本逐步移除。
- **轻量级锁**：无激烈竞争时，线程在自己的栈帧中创建 Lock Record，用 CAS 将对象头 Mark Word 替换为指向锁记录的指针，避免走操作系统互斥量。
- **重量级锁**：竞争加剧时膨胀为 `ObjectMonitor`，抢不到锁的线程进入 `BLOCKED` 状态挂起，由操作系统调度唤醒。
- **JIT 额外优化**：**锁消除**（逃逸分析确认锁对象不会逃出当前线程，直接去掉加锁，如方法内部局部 `StringBuffer`）与**锁粗化**（把循环内连续对同一对象的加解锁合并成一次）。

> [!NOTE]
> 上图是早期 HotSpot（以 JDK 8 为代表）的经典教学模型，而非 Java 语言规范强制的状态机。现代 HotSpot 在 JDK 15+ 默认不走偏向锁，且支持空闲 Monitor 的回收与 JIT 消除，面试时应主动补充版本演进。

<!--demo:锁升级可视化.html-->

### 6.4 锁粒度设计原则

1. **锁范围尽量小**：只在临界区里做内存读写，把网络调用、DB 查询、序列化和日志挪到锁外。如果在锁内做一次 50 ms 的 RPC，这把锁的全局吞吐上限就直接跌到每秒 20 次。
2. **不要为了缩小锁范围而破坏快照一致性**：如果锁内只取出可变列表的引用、锁外遍历上传，其他线程同时修改列表照样会触发并发修改异常或脏数据。正确做法是在锁内拷贝一份不可变快照，锁外再做耗时 IO。
3. **能拆则拆**：对不同业务主键（如不同订单或不同桶）分段加锁，降低无关线程的互相阻塞。

### 6.5 面试追问

- **问：`synchronized` 底层怎么保证可重入和异常自动释放？**
  - **答**：可重入靠 Monitor 记录 `_owner`（当前持有线程）和 `_recursions`（重入计数），同一线程进入时计数 `+1`，退出时 `-1`，归零才真正释放。异常自动释放靠编译器在字节码中为同步块生成异常表，无论是正常结束还是抛异常，都会执行 `monitorexit`。
- **问：为什么 `wait()` 要写在 `while` 循环里而不是 `if` 里？**
  - **答**：两个原因：① 操作系统层可能发生**虚假唤醒（Spurious Wakeup）**，线程在没有 `notify` 的情况下自己醒来；② 即使是被 `notifyAll()` 正常唤醒，从醒来到重新抢到锁之间，条件可能已经被别的线程抢先消费掉了。用 `while` 重新检查条件才能保证继续执行时前提一定成立。

## 7. CAS 与原子类

锁属于**悲观同步**（假设冲突一定会发生，先独占再操作）；CAS（Compare And Swap）则是**乐观无锁同步**的基石：不挂起线程，直接尝试原子更新，失败就重读再试。

### 7.1 CAS 原理

```text
CAS(内存地址 V, 期望旧值 A, 新值 B):
    如果 V 的当前值 == A，则把 V 改成 B，返回 true
    否则什么都不改，返回 false
```

在底层，CAS 对应一条 CPU 原子指令（x86 上的 `lock cmpxchg`，ARM 上的 `ldxr/stxr` 或 `casal`），由硬件保证“比较 + 交换”不可分割。Java 中的 `AtomicInteger.incrementAndGet()` 内部就是一个 CAS 自旋循环：读当前值 → 算 `cur + 1` → 尝试 `compareAndSet(cur, cur + 1)` → 失败则重读再试。

**易错点**：单次原子操作不等于复合业务原子。例如检查库存 `if (stock.get() > 0) stock.decrementAndGet()` 依然会超卖，因为“判正”和“扣减”是两步分离的操作，中间可能被其他线程插队。正确写法是用 CAS 循环（或 `updateAndGet`）把“校验 + 扣减”合并进同一次 CAS：

```java
boolean tryDeduct(AtomicInteger stock, int qty) {
    while (true) {
        int cur = stock.get();
        if (cur < qty) {
            return false; // 库存不足
        }
        if (stock.compareAndSet(cur, cur - qty)) {
            return true;  // 校验与扣减原子完成
        }
    }
}
```

### 7.2 CAS 的三大缺陷与解法

| 缺陷 | 原因 | 工程解法 |
|---|---|---|
| **高竞争下自旋烧 CPU** | 大量线程反复 CAS 失败重试，吞吐不升反降 | 热点计数换 `LongAdder`；复杂临界区换锁（挂起等待不烧 CPU） |
| **只能保证单个变量的原子性** | 一次 CAS 只改一个内存地址 | 将多个关联字段打包成不可变对象，用 `AtomicReference` 整体替换；或直接加锁 |
| **ABA 问题** | 值从 `A` 被改成 `B` 又改回 `A`，CAS 误以为从未变过 | 带版本号的 `AtomicStampedReference` 或布尔标记的 `AtomicMarkableReference` |

ABA 问题在普通计数场景通常无害，但在无锁栈/链表或状态机（“必须确认中间没有被别人改过”）中会导致逻辑错误：

```java
AtomicStampedReference<String> ref = new AtomicStampedReference<>("A", 1);
int[] stampHolder = new int[1];
String oldVal = ref.get(stampHolder); // 同时读出值与版本号
boolean ok = ref.compareAndSet(oldVal, "C", stampHolder[0], stampHolder[0] + 1);
```

下方两个演示分别让你观察：① 增加竞争线程后，单计数器与分段槽的 CAS 失败次数对比；② 值从甲离开又回到甲时，带版本号与不带版本号的校验结果。

<!--lab:jc-cas-->

<!--lab:jc-aba-->

### 7.3 原子类家族与 LongAdder

| 类别 | 常用类 | 典型用途 |
|---|---|---|
| 基本类型 | `AtomicInteger`、`AtomicLong`、`AtomicBoolean` | 计数器、开关、序列号 |
| 引用类型 | `AtomicReference`、`AtomicStampedReference`、`AtomicMarkableReference` | 不可变快照替换、防 ABA |
| 数组 | `AtomicIntegerArray`、`AtomicLongArray`、`AtomicReferenceArray` | 细粒度并发数组槽位 |
| 字段更新器 | `AtomicIntegerFieldUpdater`、`AtomicReferenceFieldUpdater` | 大量对象省去包装类开销（需 `volatile` 非 `private`） |
| 高并发累加器 | `LongAdder`、`LongAccumulator`、`DoubleAdder` | 高并发统计（QPS、监控打点） |

**`LongAdder` 为什么比 `AtomicLong` 快？**
`AtomicLong` 所有线程都挤在同一个 `value` 上做 CAS，高并发下大量失败重试。`LongAdder`（JDK 8 引入）采用**空间换时间 + 分段思想**：无竞争时直接更新 `base`；出现竞争时创建 `Cell[]` 数组，不同线程按哈希分散到各自的 `Cell` 上累加（且 `Cell` 上加了 `@Contended` 填充，避免伪共享），最后调用 `sum()` 时把 `base` 和所有 `Cell` 求和。

代价是 **`sum()` 不是强一致的瞬时快照**（求和过程中其他线程可能仍在累加）。因此：
- 业务余额、全局自增 ID、精确限流阈值 → 用 **`AtomicLong`**；
- 监控打点、QPS 统计（写极多、读较少、允许微弱误差）→ 用 **`LongAdder`**。

### 7.4 面试追问

- **问：什么是伪共享（False Sharing），`LongAdder` 怎么避免它？**
  - **答**：CPU 缓存以缓存行（Cache Line，常见 64 字节）为单位同步。如果两个无关变量恰好落在同一缓存行里，线程 A 修改变量 1 会导致线程 B 所在核的整个缓存行失效，平白产生缓存抖动，这就是伪共享。`LongAdder` 内部的 `Cell` 类标注了 `@jdk.internal.vm.annotation.Contended`，JVM 会在字段前后自动填充空白字节，让每个 `Cell` 独占缓存行。
- **问：CAS 一定比 `synchronized` 快吗？**
  - **答**：不一定。低到中等竞争、临界区极短时，CAS 无阻塞切换，通常更快；但高并发热点竞争下，大量线程自旋重试会白白打满 CPU，吞吐反而跌到不如 `synchronized` 或 `ReentrantLock` 排队阻塞。

## 8. AQS 源码精读

`AbstractQueuedSynchronizer`（AQS）是 JUC 锁与同步器的公共底座：`ReentrantLock`、`Semaphore`、`CountDownLatch`、`ReentrantReadWriteLock` 以及线程池的 `Worker` 内部都继承了它。搞懂 AQS，大半个 JUC 就能融会贯通。

### 8.1 AQS 的三大核心设计

```text
volatile int state        同步状态（由子类赋予含义，配合 CAS 修改）
CLH 变体双向 FIFO 队列    抢锁失败的线程包装成 Node 节点排队 + LockSupport.park() 挂起
模板方法模式              AQS 负责入队/阻塞/唤醒骨架，子类只实现 tryAcquire / tryRelease
```

不同同步器对 `state` 的复用方式：

| 同步器 | `state` 含义 | 模式 |
|---|---|---|
| `ReentrantLock` | 重入持有次数（0 表示空闲，≥1 表示被持有） | 独占 |
| `Semaphore` | 剩余可用许可数 | 共享 |
| `CountDownLatch` | 剩余倒计数（归零放行） | 共享 |
| `ReentrantReadWriteLock` | 高 16 位存读锁计数，低 16 位存写锁重入计数 | 独占 + 共享 |

### 8.2 独占模式：acquire 与 release 骨架

```java
// 独占获取骨架（简化版）
public final void acquire(int arg) {
    if (!tryAcquire(arg) &&                        // 1. 子类尝试直接获取
        acquireQueued(addWaiter(Node.EXCLUSIVE), arg)) { // 2. 失败则入队并自旋/park
        selfInterrupt();                           // 3. 若等待期间被中断，补回中断标志
    }
}

// 独占释放骨架（简化版）
public final boolean release(int arg) {
    if (tryRelease(arg)) {                         // 1. 子类尝试释放（如 state 减到 0）
        Node h = head;
        if (h != null && h.waitStatus != 0) {
            unparkSuccessor(h);                    // 2. 唤醒队首有效后继线程
        }
        return true;
    }
    return false;
}
```

完整流程（以 `ReentrantLock` 为例）：

```mermaid
flowchart TD
    subgraph Acquire["获取锁 acquire(1)"]
        direction TB
        L["lock()"] --> Q{"tryAcquire(1) 成功？"}
        Q -->|"是"| H["直接持有锁，state 更新"]
        Q -->|"否"| N["封装 Node 并 CAS 追加到队尾"]
        N --> S{"前驱是 head 且再次 tryAcquire 成功？"}
        S -->|"是"| H2["设为新 head，拿锁返回"]
        S -->|"否"| P["标记前驱状态后 LockSupport.park 挂起"]
        P -->|"被前驱 unpark 唤醒"| S
    end
    subgraph Release["释放锁 release(1)"]
        direction TB
        U["unlock()"] --> T{"tryRelease(1) 归零？"}
        T -->|"否（重入未清零）"| R1["仅递减 state，仍持锁"]
        T -->|"是"| W["unparkSuccessor 唤醒队首后继"]
    end
```

这里有两个精妙细节：
1. **入队后不会立刻睡死**：线程挂起前会检查自己是不是队首第一个等待者（前驱为 `head`），如果是就再试一次 `tryAcquire`，减少无谓的线程上下文切换。
2. **非公平插队发生在这里**：释放锁唤醒队首后继时，如果刚好有新线程闯入直接调用 `tryAcquire`（非公平锁不检查队列），新线程可能先抢走锁，被唤醒的队首抢锁失败后继续 `park`。

下方演示可以单步执行重入、逐次释放与新线程竞争，观察队首线程与新来线程谁能先拿到独占锁。

<!--lab:jc-aqs-->

### 8.3 独占与共享模式对比

| 模式 | 核心方法 | 唤醒行为 | 典型同步器 |
|---|---|---|---|
| **独占（Exclusive）** | `acquire` / `release` | 释放时只唤醒一个有效后继 | `ReentrantLock`、写锁 |
| **共享（Shared）** | `acquireShared` / `releaseShared` | 获取成功且仍有剩余资源时，继续**传播唤醒（doReleaseShared）**后续共享节点 | `Semaphore`、`CountDownLatch`、读锁 |

共享模式的 `tryAcquireShared(arg)` 返回值有三层含义：负数表示获取失败需入队；`0` 表示本次获取成功但不再有剩余资源；正数表示获取成功且后续等待的共享节点也可能成功，需要继续向后传播唤醒（例如 `CountDownLatch` 归零时一次性放行所有等待线程）。

### 8.4 Condition：多条件等待队列

`synchronized` 每个锁对象只有一个 `WaitSet`，`notifyAll()` 会把生产者和消费者一起叫醒；AQS 提供的 `ConditionObject` 允许一把锁创建**多个独立的条件队列**（如 `notFull` 和 `notEmpty`），实现精准唤醒。

- **`await()`**：把当前线程封装成节点挂到该 `Condition` 的单向等待队列尾部 → 彻底释放 AQS 锁（保存重入次数）→ `LockSupport.park()` 挂起。
- **`signal()`**：把 `Condition` 队列的队头节点**转移回 AQS 同步队列尾部**（注意：`signal` 不会让线程立刻继续运行，它仍需等当前线程 `unlock()` 后在 AQS 主队列重新竞争拿到锁，才会从 `await()` 返回）。

下方演示可以单步触发 `signal` 与 `signalAll`，直观看到节点如何从条件队列接回 AQS 同步队列并交接锁。

<!--lab:jc-condition-->

### 8.5 面试追问

- **问：为什么 AQS 的同步队列是双向链表，而 `Condition` 队列是单向链表？**
  - **答**：AQS 同步队列中的节点在抢锁前需要频繁检查自己的前驱是不是 `head`、或者跳过已取消（`CANCELLED`）的前驱节点，双向指针（`prev` / `next`）让前驱查找和断链清理都是 $O(1)$；而 `Condition` 队列操作都在持有锁的互斥环境下进行，只需按 FIFO 尾插头取，单向链表（`nextWaiter`）更省内存。
- **问：`ReentrantLock` 的可重入是怎么靠 AQS 实现的？**
  - **答**：在 `tryAcquire` 里，如果发现 `state != 0` 但当前持有线程（`getExclusiveOwnerThread()`）正是自己，就把 `state + acquires` 直接返回 `true`；`tryRelease` 每次把 `state - releases`，只有减到 `0` 时才把持有线程置 `null` 并返回 `true` 触发唤醒。因此 `lock()` 几次就必须 `unlock()` 几次。

## 9. ReentrantLock 与锁家族

日常开发默认用 `synchronized` 即可；当需要**可中断、超时放弃、公平排队、多条件队列或读写分离**时，就需要 JUC 的 `Lock` 家族。

### 9.1 ReentrantLock 核心能力

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock lock = new ReentrantLock();      // 默认非公平锁
ReentrantLock fairLock = new ReentrantLock(true); // 公平锁

lock.lock();
try {
    // 临界区
} finally {
    lock.unlock(); // 铁律：必须在 finally 里释放，防止异常导致锁泄漏
}

// 超时尝试：拿不到锁就放弃，避免无限等待或死锁
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        // 临界区
    } finally {
        lock.unlock();
    }
}
```

| 对比项 | `synchronized` | `ReentrantLock` |
|---|---|---|
| 加锁/释放 | 自动（异常自动释放） | 手动 `lock()` / `unlock()`（必须 `finally`） |
| 等待可中断 | 否 | `lockInterruptibly()` 支持 |
| 超时获取 | 否 | `tryLock(timeout, unit)` 支持 |
| 公平性 | 仅非公平 | 构造器可选公平 / 非公平（默认非公平） |
| 条件队列 | 单个（`wait`/`notify`） | 多个（`newCondition()` 精准唤醒） |
| 底层实现 | JVM 字节码 + ObjectMonitor | Java 层 AQS + `LockSupport` |

**为什么默认是非公平锁？**
公平锁通过 `hasQueuedPredecessors()` 严格禁止插队，每次释放锁都必须唤醒队首线程，伴随线程上下文切换，且唤醒期间锁处于空窗，吞吐较低。非公平锁允许刚到的活跃线程直接 CAS 抢一次，减少唤醒开销、吞吐更高；代价是极端竞争下队列里的线程可能发生饥饿。

### 9.2 用 ReentrantLock + Condition 实现有界环形队列

面试常考“手写阻塞队列”，核心正是用一把 `ReentrantLock` + 两个 `Condition`（`notFull` / `notEmpty`）配合固定长度数组的环形索引（`putIndex`、`takeIndex` 到末尾回绕到 `0`）：

```java
import java.util.concurrent.locks.*;

public class BoundedRingQueue<T> {
    private final Object[] items;
    private int putIndex, takeIndex, count;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notFull = lock.newCondition();
    private final Condition notEmpty = lock.newCondition();

    public BoundedRingQueue(int capacity) {
        this.items = new Object[capacity];
    }

    public void put(T item) throws InterruptedException {
        lock.lock();
        try {
            while (count == items.length) {
                notFull.await();
            }
            items[putIndex] = item;
            putIndex = (putIndex + 1) % items.length;
            count++;
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public T take() throws InterruptedException {
        lock.lock();
        try {
            while (count == 0) {
                notEmpty.await();
            }
            T item = (T) items[takeIndex];
            items[takeIndex] = null; // 帮助 GC
            takeIndex = (takeIndex + 1) % items.length;
            count--;
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
```

下方演示可以填满环形队列、取出元素再补入，观察头尾指针回绕与满/空阻塞边界。

<!--lab:jc-ring-->

### 9.3 读写锁：ReentrantReadWriteLock

读多写少场景下，独占锁会让多个纯读线程白白排队。`ReentrantReadWriteLock` 拆成**读锁（共享）**和**写锁（独占）**：**读读共享、读写互斥、写写互斥**。

```java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();
Lock readLock = rw.readLock();
Lock writeLock = rw.writeLock();

// 锁降级标准写法：写锁 → 拿读锁 → 释放写锁 → 继续安全读 → 释放读锁
writeLock.lock();
try {
    updateCache();
    readLock.lock();      // 在释放写锁前先拿到读锁（降级）
} finally {
    writeLock.unlock();   // 释放写锁，仍持有读锁，防止其他写线程插队改脏数据
}
try {
    useCache();
} finally {
    readLock.unlock();
}
```

- **支持锁降级，不支持锁升级**：持有读锁时去申请写锁会直接死锁（因为当前线程自己还占着读锁不放，写锁永远等不到读计数归零）。
- **写饥饿风险**：默认非公平模式下，读请求源源不断时写锁可能长时间拿不到；写比例不低时需评估公平模式或换方案。

下方演示可以依次执行“写锁降级为读锁”与“读锁尝试升级为写锁”，直观看到升级为什么会卡死。

<!--lab:jc-rw-->

### 9.4 StampedLock：乐观读（JDK 8）

`StampedLock` 在悲观读锁、写锁之外增加了**乐观读（`tryOptimisticRead()`）**：读操作不真正加锁，只拿一个版本号戳（`stamp`），把共享字段拷贝到局部变量后调用 `validate(stamp)` 校验期间是否发生过写入；若失败再退化为悲观读锁重读。

```java
import java.util.concurrent.locks.StampedLock;

public class Point {
    private double x, y;
    private final StampedLock sl = new StampedLock();

    public double distanceFromOrigin() {
        long stamp = sl.tryOptimisticRead(); // 不加锁，只拿版本戳
        double curX = x, curY = y;           // 必须先拷贝到局部变量
        if (!sl.validate(stamp)) {           // 期间发生过写？
            stamp = sl.readLock();           // 退化为悲观读锁重读
            try {
                curX = x;
                curY = y;
            } finally {
                sl.unlockRead(stamp);
            }
        }
        return Math.hypot(curX, curY);
    }
}
```

**注意**：`StampedLock` **不可重入**、不支持 `Condition`，且在悲观锁模式下中断处理不当可能导致 CPU 飙高（应优先用 `readLockInterruptibly()`）。仅适合“读极多、写很少、临界区极短”的场景。

下方演示可以在两次字段读取之间移动写入时点，观察混合快照如何被 `validate` 拦下。

<!--lab:jc-stamp-->

### 9.5 面试追问

- **问：为什么 `StampedLock` 乐观读必须先拷贝到局部变量再校验？**
  - **答**：因为乐观读不阻塞写线程，如果在 `validate(stamp)` 之后直接再次读取共享字段，读到的可能是校验之后被新写入修改过的值。先拷贝到局部变量、再校验 `stamp`，就能保证“局部变量里的这一组值在读取期间没有被写线程打断”。

## 10. 并发集合

`HashMap`、`ArrayList` 都不是线程安全的；用 `Collections.synchronizedMap` 或 `Vector` 虽然安全，但全局一把粗粒度大锁并发度太低。JUC 针对不同读写比例提供了专用并发容器。

### 10.1 常用并发容器总览

| 并发容器 | 替代的非安全容器 | 核心并发策略 |
|---|---|---|
| `ConcurrentHashMap` | `HashMap` | 桶级细粒度锁（CAS + `synchronized`）+ 无锁读 |
| `CopyOnWriteArrayList` | `ArrayList` | 写时复制整份数组 + 无锁读快照 |
| `CopyOnWriteArraySet` | `HashSet` | 底层委托 `CopyOnWriteArrayList` |
| `ConcurrentLinkedQueue` | `LinkedList` | 无锁 CAS 链表队列 |
| `BlockingQueue` 家族 | `Queue` | 锁 + `Condition` 阻塞存取（生产者-消费者核心） |
| `ConcurrentSkipListMap` | `TreeMap` | 跳表 + CAS，支持高并发有序遍历 |

### 10.2 ConcurrentHashMap：JDK 7 vs JDK 8

| 维度 | JDK 7 | JDK 8+ |
|---|---|---|
| 数据结构 | `Segment[]` + `HashEntry[]` + 链表 | `Node[]` + 链表 + 红黑树（链表长度 ≥ 8 且数组容量 ≥ 64 树化） |
| 锁机制 | 分段锁（每个 `Segment` 一把 `ReentrantLock`，默认 16 段） | **空桶 CAS 无锁插入** + **非空桶 `synchronized` 锁头节点** |
| 并发度 | 受限于 `Segment` 数量 | 等于桶数组长度，随扩容自动提升 |
| 计数方式 | 尝试无锁汇总，失败再锁全部分段 | `baseCount` + `CounterCell[]`（同 `LongAdder` 分段思想） |

关键实现细节：
1. **读操作无锁**：`Node` 的 `val` 和 `next` 都用 `volatile` 修饰，正常 `get()` 全程不加锁。
2. **多线程协助扩容（`helpTransfer`）**：扩容时把已迁移完的旧桶替换成 `ForwardingNode`，其他线程在 `put` 时撞见它不会傻等，而是帮忙一起把剩余桶迁移到新表。扩容按哈希高位分流：桶下标要么留在原位 `i`，要么移动到 `i + oldCap`。
3. **`sizeCtl` 控制位**：`-1` 表示正在初始化；负数表示正在扩容；正数表示下次扩容阈值。
4. **弱一致迭代器**：遍历时不会抛 `ConcurrentModificationException`，可能看到也可能看不到遍历中途的修改。
5. **禁止 `null` key 和 `null` value**：避免并发下 `get(k) == null` 无法区分“键不存在”还是“值为 `null`”（单线程 `HashMap` 可以再调 `containsKey` 区分，多线程下两次调用之间状态可能已变）。

**易错点：容器线程安全 ≠ 复合操作安全**
`if (!map.containsKey(k)) map.put(k, v)` 两步组合不是原子的，两个线程可能同时通过检查并互相覆盖。必须使用内置的原子方法：
- `putIfAbsent(k, v)`：不存在才写入；
- `computeIfAbsent(k, key -> create(key))`：桶级锁内按需懒加载（注意：JDK 8 中不要在 `computeIfAbsent` 回调里递归更新同一个 `Map`，可能死循环/死锁）；
- `merge(k, 1, Integer::sum)`：原子累加计数。

下方演示可以调整两个键的哈希码，观察桶索引计算与扩容后高位分流的过程。

<!--lab:jc-bins-->

### 10.3 CopyOnWriteArrayList：读多写少

```java
CopyOnWriteArrayList<String> listeners = new CopyOnWriteArrayList<>();
listeners.add("audit"); // 加锁 → Arrays.copyOf 复制新数组 → 写入 → 替换 volatile 数组引用
String first = listeners.get(0); // 无锁直接读当前数组快照
```

- **优点**：读完全无锁、读写互不阻塞、迭代遍历绝不抛 `ConcurrentModificationException`（迭代器永远持有创建那一刻的数组快照）。
- **缺点**：每次写都要 $O(n)$ 拷贝整个数组，内存瞬间翻倍；只能保证**最终一致性**（读线程可能短暂看到旧快照）。
- **适用场景**：读远多于写、元素数量不大的配置列表、事件监听器列表、黑白名单。写频繁或百万级大列表绝对不能用。

下方演示可以在追加过程中创建迭代器快照，直观计算每次写的数组复制量与快照保留的旧数组空间。

<!--lab:jc-copy-->

### 10.4 BlockingQueue 家族

`BlockingQueue` 是线程池任务队列与生产者-消费者模式的标准组件，提供四套语义清晰的 API：

| 操作 | 抛异常 | 返回特殊值 | 一直阻塞 | 超时等待 |
|---|---|---|---|---|
| 入队 | `add(e)` | `offer(e)`（满返回 `false`） | `put(e)` | `offer(e, time, unit)` |
| 出队 | `remove()` | `poll()`（空返回 `null`） | `take()` | `poll(time, unit)` |
| 查看队头 | `element()` | `peek()`（空返回 `null`） | 不支持 | 不支持 |

常见实现选型：

| 实现类 | 底层结构 | 锁设计 | 是否有界 | 典型用途 |
|---|---|---|---|---|
| `ArrayBlockingQueue` | 定长数组 | 单锁 + 双 `Condition` | **必须有界** | 固定容量背压缓冲 |
| `LinkedBlockingQueue` | 单向链表 | **双锁分离**（`putLock` / `takeLock`） | 默认 `Integer.MAX_VALUE`（**务必显式传容量**） | 高吞吐生产者-消费者 |
| `SynchronousQueue` | 无存储槽 | CAS / 队列配对 | **容量为 0** | 直接手递手交接（`CachedThreadPool`） |
| `PriorityBlockingQueue` | 二叉堆 | 单锁 | 无界 | 按优先级调度任务 |
| `DelayQueue` | 优先队列 | 单锁 | 无界 | 定时延迟任务（元素实现 `Delayed`） |

### 10.5 面试追问

- **问：为什么 `ConcurrentHashMap` 在 JDK 8 把 `ReentrantLock` 换成了 `synchronized`？**
  - **答**：① JDK 6 之后 `synchronized` 经过锁优化性能已与 `ReentrantLock` 相当；② 锁粒度细化到每个桶头节点后，如果每个桶都持有一个 `ReentrantLock` 对象会带来巨大的内存开销，而 `synchronized` 直接复用节点自身的对象头，无需额外对象。
- **问：`ArrayBlockingQueue` 和 `LinkedBlockingQueue` 怎么选？**
  - **答**：需要严格内存上限、避免节点 GC 选 `ArrayBlockingQueue`；生产和消费并发都很高、追求读写并行吞吐且记得显式指定容量时，选 `LinkedBlockingQueue`。线上严禁使用未指定容量的无界 `LinkedBlockingQueue`。

## 11. 线程池 ThreadPoolExecutor 精读

线程池是 Java 并发面试的绝对高频王，既考 7 个参数和执行流程，也考拒绝策略、优雅关闭和参数估算。

### 11.1 为什么要用线程池

1. **复用线程**：省去频繁向操作系统创建/销毁线程的开销；
2. **控制并发上限**：保护 CPU、内存和下游数据库不被突发流量打垮；
3. **统一治理**：排队、拒绝、命名、监控和优雅停机收口到一处。

### 11.2 七个核心参数

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger seq = new AtomicInteger(1);
ThreadPoolExecutor pool = new ThreadPoolExecutor(
        4,                                        // 1. corePoolSize：核心线程数
        8,                                        // 2. maximumPoolSize：最大线程数
        60L, TimeUnit.SECONDS,                    // 3+4. keepAliveTime + unit：非核心线程空闲存活时间
        new ArrayBlockingQueue<>(100),            // 5. workQueue：有界任务队列
        r -> {                                    // 6. threadFactory：自定义线程名，排查必备
            Thread t = new Thread(r, "order-worker-" + seq.getAndIncrement());
            t.setDaemon(false);
            return t;
        },
        new ThreadPoolExecutor.AbortPolicy()      // 7. handler：饱和拒绝策略
);
```

### 11.3 任务提交执行流程

```mermaid
flowchart TD
    S["提交任务 execute(r)"] --> C1{"工作线程数 < corePoolSize？"}
    C1 -->|"是"| A1["创建核心线程执行"]
    C1 -->|"否"| Q{"workQueue 能入队？"}
    Q -->|"是"| A2["进入任务队列排队"]
    Q -->|"否（队列已满）"| C2{"工作线程数 < maximumPoolSize？"}
    C2 -->|"是"| A3["创建非核心（救急）线程执行"]
    C2 -->|"否"| R["执行拒绝策略 handler"]
```

**一句话口诀：先核心线程 → 再任务队列 → 再救急线程 → 最后拒绝策略。**

**两个反直觉细节**：
1. 只要当前线程数还没达到 `corePoolSize`，即使已有核心线程空闲，提交新任务也会继续新建核心线程（除非调用 `prestartAllCoreThreads()` 预先启动）。
2. **`maximumPoolSize` 只有在队列满了之后才会生效**！如果你传了一个无界队列（如 `new LinkedBlockingQueue<>()`），队列永远填不满，救急线程永远不会被创建。

下方演示可以逐个增加突发任务，观察线程池是先排队还是先扩容，并对比切换成无界队列后的变化。

<!--lab:jc-admit-->

### 11.4 四种拒绝策略与选型

| 策略 | 行为 | 风险与适用场景 |
|---|---|---|
| `AbortPolicy`（默认） | 直接抛出 `RejectedExecutionException` | **最透明**，核心交易推荐，配合上游限流/降级快速失败 |
| `CallerRunsPolicy` | 退回给**调用者线程**直接同步执行 | 自动背压降速、不丢任务；但**注意**：如果调用者是 Tomcat/Netty IO 线程，慢任务会把入口网关拖死 |
| `DiscardPolicy` | 静默丢弃新任务，不抛异常 | 适合可丢弃的统计/埋点；若配合 `submit()`，调用方拿到的 `Future.get()` 会永久阻塞 |
| `DiscardOldestPolicy` | 丢弃队头最旧任务，重试提交新任务 | 适合实时行情等“新数据覆盖旧数据”场景，同样有旧 `Future` 悬挂风险 |

下方演示可以切换四种拒绝策略，追踪满池时第 6 个任务去哪了、谁承担了执行时间。

<!--lab:jc-reject-->

### 11.5 Executors 工厂方法的坑

阿里《Java 开发手册》明确禁止直接使用 `Executors` 创建线程池，原因在于默认参数失控：

| 工厂方法 | 隐藏参数 | 线上隐患 |
|---|---|---|
| `newFixedThreadPool` | `LinkedBlockingQueue`（容量 `Integer.MAX_VALUE`） | 消费慢时队列无限堆积 → **OOM** |
| `newSingleThreadExecutor` | 同上 | 同上 → **OOM** |
| `newCachedThreadPool` | `SynchronousQueue` + 最大线程 `Integer.MAX_VALUE` | 突发流量无限建线程 → **线程爆炸 / OOM** |
| `newScheduledThreadPool` | `DelayedWorkQueue` + 最大线程 `Integer.MAX_VALUE` | 同上 |

**规范**：一律手动 `new ThreadPoolExecutor(...)`，明确指定**有界队列、合理上下限、可辨识线程名、明确的拒绝策略**。

### 11.6 execute vs submit、线程池状态与优雅关闭

- **`execute(Runnable)`**：无返回值；任务抛未捕获异常会直接打到线程的 `UncaughtExceptionHandler`（控制台可见）。
- **`submit(Callable/Runnable)`**：内部同样走 `execute`，但用 `FutureTask` 包装；任务里的异常会被吞进 `FutureTask`，**不调用 `future.get()` 就完全看不到异常**。

线程池的五种生命周期状态（存在同一个 `AtomicInteger ctl` 的高 3 位，低 29 位存工作线程数）：

```mermaid
flowchart LR
    R["RUNNING"] -->|"shutdown()"| S["SHUTDOWN"]
    R -->|"shutdownNow()"| P["STOP"]
    S --> T["TIDYING"]
    P --> T
    T -->|"terminated()"| X["TERMINATED"]
```

- `RUNNING`：接新任务 + 处理队列；
- `SHUTDOWN`：不接新任务，但继续把队列里已有的做完；
- `STOP`：不接新任务、清空队列并返回未执行任务列表、向运行中的线程发 `interrupt()`。

**优雅关闭标准模板（先礼后兵）**：

```java
pool.shutdown(); // 1. 停止接收新任务，继续执行存量任务
try {
    if (!pool.awaitTermination(30, TimeUnit.SECONDS)) { // 2. 等待宽限期
        List<Runnable> dropped = pool.shutdownNow();    // 3. 超时强行中断，取回未执行任务
        System.err.println("强制关闭，未执行任务数: " + dropped.size());
        if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
            System.err.println("仍有任务未响应中断，需人工排查");
        }
    }
} catch (InterruptedException e) {
    pool.shutdownNow();
    Thread.currentThread().interrupt();
}
```

下方演示可以调整宽限期并切换任务是否响应中断，观察关闭时队列退回和未完成任务数量。

<!--lab:jc-shutdown-->

### 11.7 面试追问

- **问：核心线程空闲时会被回收吗？**
  - **答**：默认不会。核心线程在 `getTask()` 中调用 `workQueue.take()` 无限阻塞等待新任务，而非核心线程调用 `workQueue.poll(keepAliveTime, unit)` 超时退出。但只要调用 `pool.allowCoreThreadTimeOut(true)`（且 `keepAliveTime > 0`），核心线程空闲超时后同样会被回收。
- **问：线程池里某个线程执行任务抛异常了，这个线程会怎样？**
  - **答**：如果是 `execute()` 且未捕获异常，当前工作线程会退出销毁，线程池随后再补建一个新线程维持数量；如果是 `submit()`，异常被 `FutureTask` 捕获保存，工作线程不受影响继续复用。

## 12. ThreadLocal 与内存泄漏

`ThreadLocal` 不是用来“同步共享变量”的，而是用来**做线程隔离**的——每个线程各持一份独立副本，互不干扰。

### 12.1 底层原理

反直觉但最关键的一句话：**数据并不存在 `ThreadLocal` 对象里，而是存在每个 `Thread` 对象自己身上。**

```text
Thread 对象
  └── ThreadLocal.ThreadLocalMap threadLocals
        └── Entry[] table（开放地址法：线性探测解决哈希冲突）
              └── Entry extends WeakReference<ThreadLocal<?>>
                    ├── key   = ThreadLocal 对象（弱引用）
                    └── value = 当前线程存的值（强引用）
```

当你调用 `tl.set(val)` 或 `tl.get()` 时，实际是先拿到 `Thread.currentThread()`，再取出它的 `threadLocals` Map，以当前 `tl` 实例为 key 存取 value。典型用途包括：保存请求上下文（`userId`、`traceId`）、Spring 事务绑定的数据库连接、以及非线程安全工具类的线程私有实例（如旧代码里的 `SimpleDateFormat`，新代码优先用线程安全的 `DateTimeFormatter`）。

### 12.2 线程池下的两大隐患：数据串用与内存泄漏

**隐患一：线程复用导致身份串用**
线程池里的工作线程处理完请求 A 后不会销毁，马上接手请求 B。如果请求 A 用完 `ThreadLocal` 忘了 `remove()`，请求 B 就可能读到用户 A 的身份或上下文——这是严重的安全事故。

下方演示可以切换第二个请求落到的工作线程，对比加上 `remove()` 清理前后的身份串用现象。

<!--lab:jc-local-->

**隐患二：弱引用 key + 强引用 value 导致内存泄漏**

```mermaid
flowchart TD
    T["线程池核心线程（长期存活）"] --> M["threadLocals（ThreadLocalMap）"]
    M --> E["Entry 数组"]
    E -->|"弱引用（外部无强引用后 GC 变 null）"| K["key = null"]
    E -->|"强引用（只要线程不死就无法回收）"| V["value（业务大对象）"]
```

- **为什么 key 要设计成弱引用？** 防止局部 `ThreadLocal` 变量失去外部强引用后，连 `ThreadLocal` 自身都被 `ThreadLocalMap` 强引用拉住无法回收。
- **为什么还会泄漏？** key 被 GC 变成 `null` 后，Entry 成了 `(null → value)` 脏条目。只要线程不退出（线程池核心线程几乎永生），`value` 依然被强引用链牢牢拉住。虽然 `ThreadLocalMap` 在后续 `set`/`get`/`remove` 时会顺带探测清理部分 `key == null` 的脏条目，但如果之后不再调用，内存就会一直漏着。

**唯一可靠的防线：在 `try-finally` 中强制 `remove()`**

```java
private static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

public void handleRequest(String traceId) {
    TRACE_ID.set(traceId);
    try {
        doBusiness(); // 下游随时 TRACE_ID.get()
    } finally {
        TRACE_ID.remove(); // 同时杜绝内存泄漏和线程池串数据
    }
}
```

下方演示可以让 `ThreadLocal` 键失去强引用并触发回收，对比主动 `remove()` 与被动等待清扫时 `value` 的存活情况。

<!--lab:jc-retain-->

### 12.3 跨线程上下文传递

| 方案 | 传递时机 | 线程池是否适用 | 说明 |
|---|---|---|---|
| `ThreadLocal` | 不传递 | 否 | 仅当前线程可见 |
| `InheritableThreadLocal` | `new Thread()` 创建子线程那一刻拷贝 | **不适用** | 池化线程早已创建并反复复用，会读到旧值或串任务 |
| `TransmittableThreadLocal`（阿里 TTL） | 任务提交时捕获、执行时回放、结束后恢复 | **适用** | 包装 `Runnable`/`Executor`，线上链路追踪标配 |
| `ScopedValue`（JDK 21+ 预览 / 演进） | 结构化作用域内不可变绑定 | 适合虚拟线程 | 自动随作用域结束释放，不可变且比 `ThreadLocal` 更轻量 |

### 12.4 面试追问

- **问：既然 key 是弱引用会导致 `key == null` 的脏 Entry，那把 key 改成强引用不就行了吗？**
  - **答**：不行，改成强引用更糟——连 `ThreadLocal` 对象本身都无法被 GC 回收，key 和 value 会一起泄漏。弱引用至少保证 `ThreadLocal` 自身能回收，并给 `ThreadLocalMap` 留下 `key == null` 这个可识别的脏标记以便顺手清理；而根本解法永远是把 `ThreadLocal` 声明为 `private static final` 并在 `finally` 里调用 `remove()`。

## 13. 并发工具类

`CountDownLatch`、`CyclicBarrier` 和 `Semaphore` 是 JUC 中出镜率最高的三个协作工具，面试常考它们的语义区别和典型误区。

### 13.1 CountDownLatch：一次性倒计数门闩

让一个或多个线程等待**其他 N 个事件全部完成**后再继续往下走（底层基于 AQS 共享模式，`state` 为剩余计数）：

```java
CountDownLatch latch = new CountDownLatch(3);
for (int i = 0; i < 3; i++) {
    int id = i;
    pool.execute(() -> {
        try {
            loadPart(id);
        } finally {
            latch.countDown(); // 必须放 finally，防止某任务抛异常导致主线程永远卡死
        }
    });
}
boolean ok = latch.await(5, TimeUnit.SECONDS); // 生产建议带超时
```

**易错点**：
1. 计数归零后**不能重置复用**；
2. 同一个任务如果因重试或 bug 调用了多次 `countDown()`，会把计数提前减到 0，导致其他任务还没跑完就提前放行；
3. `countDown()` 只表示“结束了”，不区分成功还是异常，需要额外记录成功状态。

下方演示可以让同一个任务重复倒数，再开启按任务去重，观察门闩为何会提前打开。

<!--lab:jc-latch-->

### 13.2 CyclicBarrier：可循环同步屏障

让 N 个对等线程**互相等齐**，全部到达屏障点后同时放行，并且可以选配一个 `barrierAction`（由最后一个到达的线程执行），放行后自动重置进入下一代（Generation），适合多轮分片并行计算。

```java
CyclicBarrier barrier = new CyclicBarrier(3, () -> System.out.println("本轮全部到达，汇总结果"));
for (int i = 0; i < 3; i++) {
    pool.execute(() -> {
        try {
            computePhase1();
            barrier.await(3, TimeUnit.SECONDS); // 等待其他线程，超时会破坏当前屏障
            computePhase2();
        } catch (InterruptedException | BrokenBarrierException | TimeoutException e) {
            Thread.currentThread().interrupt();
        }
    });
}
```

如果等待期间有任意线程超时或被中断，当前这一代屏障会被标记为 **broken**，其余正在等待的线程都会收到 `BrokenBarrierException`，需要调用 `reset()` 重建后才能再次使用。

下方演示可以模拟“两人到达后触发超时，再重建让三人到齐”，观察屏障换代与破坏行为。

<!--lab:jc-barrier-->

| 对比项 | `CountDownLatch` | `CyclicBarrier` |
|---|---|---|
| 核心语义 | 等待 N 个外部事件完成（裁判等选手） | N 个线程互相等齐再出发（驴友集合） |
| 角色分工 | `countDown()` 与 `await()` 通常是不同线程 | 每个参与线程都调用 `await()` |
| 可否复用 | 一次性，归零即废 | 可循环复用（支持 `reset()`） |
| 底层实现 | AQS 共享模式 | `ReentrantLock` + `Condition` |
| 附加动作 | 无 | 支持 `barrierAction` 回调 |

### 13.3 Semaphore：信号量与并发度控制

`Semaphore` 维护一组许可（底层同样是 AQS 共享模式，`state` 为剩余许可数），用来限制**同时进入某段资源的最大并发数**（如控制访问外部弱接口或数据库连接池的并发量）：

```java
Semaphore permits = new Semaphore(5); // 最多 5 个并发在途

if (permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
    try {
        callDownstream();
    } finally {
        permits.release(); // 只有 acquire 成功才 release！
    }
} else {
    fallback();
}
```

**两个高频坑**：
1. **并发度 ≠ QPS 速率**：`Semaphore(5)` 限制的是**同一时刻最多 5 个在途请求**。如果单次调用耗时从 100 ms 降到 10 ms，同样 5 个许可，每秒吞吐就会从 50 QPS 飙升到 500 QPS。要限制每秒速率（QPS），应使用令牌桶或滑动窗口限流器，而不是信号量。
2. **不要在未拿到许可时 `release()`**：`Semaphore` 不校验归还线程是否是获取线程，多调一次 `release()` 会凭空增加许可上限。

下方演示可以保持许可数不变、缩短单次占用时间，直观看到 `Semaphore` 控制的是在途并发数而非 QPS 速率。

<!--lab:jc-permits-->

### 13.4 Exchanger（了解）

`Exchanger<V>` 用于两个线程在同步点对称交换数据（先到的阻塞等待对方调用 `exchange(data)`），偶尔用于双缓冲区切换，校招极少深挖。

### 13.5 面试追问

- **问：`CountDownLatch` 为什么必须把 `countDown()` 放在 `finally` 里，且 `await()` 建议带超时？**
  - **答**：如果工作线程抛出未捕获异常提前退出而没执行 `countDown()`，计数永远无法归零，调用无参 `await()` 的主线程会永久挂起。放进 `finally` 保证无论成败都倒数，同时 `await(timeout)` 兜底极端卡死场景。

## 14. CompletableFuture 与异步编程

传统的 `Future` 只能通过阻塞 `get()` 或轮询 `isDone()` 拿结果，难以编排多路并行调用。JDK 8 引入的 `CompletableFuture` 实现了 `CompletionStage`，支持声明式的异步流水线编排与异常恢复。

### 14.1 创建与编排核心 API

```java
import java.util.concurrent.*;

ExecutorService bizPool = Executors.newFixedThreadPool(8);

// 1. 显式传入业务线程池（生产严禁默认用 commonPool 跑阻塞 IO）
CompletableFuture<String> userFuture = CompletableFuture.supplyAsync(this::queryUser, bizPool);
CompletableFuture<Integer> scoreFuture = CompletableFuture.supplyAsync(this::queryScore, bizPool);

// 2. 并行汇合：两路都完成后合并结果
CompletableFuture<String> summary = userFuture
        .thenCombine(scoreFuture, (user, score) -> user + ":" + score)
        .orTimeout(500, TimeUnit.MILLISECONDS)    // JDK 9+ 原生超时
        .exceptionally(ex -> "fallback-result");  // 异常兜底

String result = summary.join();
```

常用编排方法速查：

| 方法 | 作用 | 类比 / 选型要点 |
|---|---|---|
| `runAsync` / `supplyAsync` | 启动无返回值 / 有返回值异步任务 | 务必传自定义 `Executor` |
| `thenApply` | 同步转换上一步结果，返回新值 | 类比 Stream 的 `map` |
| `thenCompose` | 把上一步结果交给**下一个异步任务**并拍平 | 类比 Stream 的 `flatMap`，避免嵌套 `CompletableFuture<CompletableFuture<T>>` |
| `thenAccept` / `thenRun` | 消费结果 / 完成后执行无参动作 | 末端收尾 |
| `thenCombine` | 合并两个并行任务的结果 | 并行扇出再扇入 |
| `allOf` / `anyOf` | 等待全部完成 / 任意一个完成 | `allOf` 返回 `Void`，需分别从原 Future 取值 |

**关键路径意识**：多路并行任务在 `thenCombine` / `allOf` 处汇合时，总耗时取决于**最慢的那一条分支**；若写成串行 `thenCompose`，总耗时则是两条分支之和。

下方演示可以调整两路耗时并切换串行/并行依赖，直观观察汇合点前的关键路径变化。

<!--lab:jc-future-->

### 14.2 异常传播与恢复位置

异步链里的异常不会主动打日志，而是沿着链路向后传递（跳过中间的 `thenApply`/`thenAccept`），直到遇到异常处理节点，或在调用 `get()`/`join()` 时包装成 `ExecutionException`/`CompletionException` 抛出。

| 异常处理方法 | 触发时机 | 能否返回兜底值 |
|---|---|---|
| `exceptionally(ex -> ...)` | 仅上游抛异常时触发 | 能（恢复为正常值，后续节点继续执行） |
| `handle((val, ex) -> ...)` | 无论成功失败都触发 | 能（统一加工结果或兜底） |
| `whenComplete((val, ex) -> ...)` | 无论成功失败都触发 | 不能（只观察/记日志，原结果或异常继续向后传） |

**注意恢复位置**：把 `exceptionally` 放在链路中间，下游节点（如加价、落库）会拿着兜底值继续往下跑；放在整条链末端，上游异常则会直接跳过中间步骤落到最终兜底。

下方演示可以移动兜底节点的位置并让上游失败，对比下游加价逻辑是否仍会执行。

<!--lab:jc-recover-->

### 14.3 ForkJoinPool 与工作窃取

不指定线程池时，`CompletableFuture` 和 `parallelStream()` 共用全局的 **`ForkJoinPool.commonPool()`**（默认线程数为 `CPU 核数 - 1`）。

`ForkJoinPool` 专为 **CPU 密集型分治计算**设计：
- **分治（Fork/Join）**：把大任务拆成小任务递归求解再合并；
- **工作窃取（Work-Stealing）**：每个工作线程维护一个双端队列（Deque）。线程自己从队头（LIFO）取本地刚拆出来的子任务（局部性好），空闲线程则从其他忙碌线程的**队尾（FIFO）**窃取大任务，降低队列两端的竞争并自动平衡负载。

```java
import java.util.concurrent.RecursiveTask;

class SumTask extends RecursiveTask<Long> {
    private final long[] arr;
    private final int lo, hi;

    SumTask(long[] arr, int lo, int hi) {
        this.arr = arr; this.lo = lo; this.hi = hi;
    }

    @Override
    protected Long compute() {
        if (hi - lo <= 1024) {
            long sum = 0;
            for (int i = lo; i < hi; i++) sum += arr[i];
            return sum;
        }
        int mid = (lo + hi) >>> 1;
        SumTask left = new SumTask(arr, lo, mid);
        SumTask right = new SumTask(arr, mid, hi);
        left.fork();                          // 异步推入本地队列
        return right.compute() + left.join(); // 当前线程算右半边，再等左半边汇总
    }
}
```

下方演示对比了工作线程从双端队列本地端取任务与空闲线程从另一端窃取任务时的负载变化。

<!--lab:jc-steal-->

**生产踩坑警告**：不要在 `commonPool` 里做阻塞 IO（RPC、查库、读文件），也不要在异步回调里调另一个同池任务的 `.join()`——前者会把全局共享池拖垮，后者可能把所有工作线程都堵死在等待上，形成**线程池饥饿死锁**。

### 14.4 面试追问

- **问：`thenApply` 和 `thenApplyAsync` 的区别？**
  - **答**：`thenApply` 如果上游任务已经完成，就在调用 `thenApply` 的当前线程直接执行；若上游未完成，就在完成上游任务的那个工作线程上接着执行。`thenApplyAsync` 则会把回调作为新任务重新提交到指定线程池（或默认 `commonPool`）异步执行。
- **问：为什么 `CompletableFuture` 生产环境必须传自定义线程池？**
  - **答**：默认 `commonPool` 是全局共享且按 `CPU 核数 - 1` 配置的，不适合阻塞 IO，且一个业务的慢请求会连累同进程里所有 `parallelStream` 和其他异步链路；同时 `commonPool` 里都是守护线程，主线程退出会直接中断任务。

## 15. 死锁、活锁与饥饿

并发故障里最经典的是死锁，面试固定问三件事：**四个必要条件、怎么预防、线上怎么排查**。

### 15.1 死锁的四个必要条件

以下四个条件**同时成立**才会发生死锁，破坏任意一条即可预防：

1. **互斥**：资源同一时刻只能由一个线程占有；
2. **持有并等待**：线程拿着资源 A 不放，同时阻塞等待资源 B；
3. **不可剥夺**：资源只能由持有线程主动释放，不能被强行抢走；
4. **循环等待**：存在环形等待链（T1 等 T2 的锁，T2 等 T1 的锁，或多人闭环）。

```mermaid
flowchart LR
    T1["线程 1"] -->|"持有"| A["锁 A"]
    T1 -->|"等待"| B["锁 B"]
    T2["线程 2"] -->|"持有"| B
    T2 -->|"等待"| A
```

```java
// 经典死锁示例：两线程按相反顺序获取同一对锁
Object lockA = new Object();
Object lockB = new Object();

new Thread(() -> {
    synchronized (lockA) {
        try { Thread.sleep(50); } catch (InterruptedException ignored) {}
        synchronized (lockB) {}
    }
}, "t1").start();

new Thread(() -> {
    synchronized (lockB) {
        try { Thread.sleep(50); } catch (InterruptedException ignored) {}
        synchronized (lockA) {}
    }
}, "t2").start();
```

### 15.2 预防与避免

| 策略 | 破坏的条件 | 工程落地方式 |
|---|---|---|
| **全局统一加锁顺序**（首选） | 循环等待 | 多把锁按统一顺序申请（例如按账户 ID 升序加锁），零额外开销 |
| **限时加锁 + 释放重试** | 不可剥夺 | 用 `ReentrantLock.tryLock(timeout)`，拿不到第二把锁就把第一把也释放掉 |
| **一次性申请全部资源** | 持有并等待 | 统一资源管理器原子分配，要么全给要么全不给 |
| **缩小锁范围 / 无锁化** | 削弱互斥 | 改用不可变对象、原子类或 `ThreadLocal` |

下方演示可以构建三线程的锁等待闭环，再让其中一个线程超时撤回并释放原锁，观察等待图上的环如何被打破。

<!--lab:jc-cycle-->

### 15.3 死锁检测与线上排查

1. **`jstack` 命令行**（最常用）：
   ```bash
   jps -l                    # 找到 Java 进程 pid
   jstack <pid> > dump.txt   # 导出线程堆栈
   ```
   JVM 会自动检测并在文件末尾打印 `Found one Java-level deadlock`，直接列出互相等待的线程、各自 `locked` 和 `waiting to lock` 的锁地址以及源码行号。
2. **Arthas 热诊断**：执行 `thread -b` 直接找出当前阻塞其他线程最多的持锁线程。
3. **程序内监控**：调用 `ManagementFactory.getThreadMXBean().findDeadlockedThreads()` 定时巡检告警。

### 15.4 活锁与饥饿

- **活锁（Livelock）**：线程没有阻塞（状态仍是 `RUNNABLE`），但双方都在不断谦让或同步重试，导致谁都推进不了（类似走廊里两人同时往同一边让路）。排查时 `jstack` 不会报 deadlock，需看重复动作日志。**解法**：在退避重试时加入**随机退避时间（Randomized Backoff）**打破对称。
- **饥饿（Starvation）**：某些线程长期拿不到锁或 CPU（例如非公平锁下高竞争、读写锁下读线程源源不断导致写线程长期饿死）。**解法**：缩短持锁时间、按需启用公平锁或限流隔离。

下方演示展示了两个线程同步退让为何一直无法推进，拉开重试间隔后可以观察第一次错开竞争的时刻。

<!--lab:jc-livelock-->

### 15.5 面试追问

- **问：线上没出现 `Found one Java-level deadlock`，但接口全部超时卡死，可能是什么原因？**
  - **答**：常见三种情况：① 锁内做慢 IO 导致大量线程 `BLOCKED` 在同一把锁上（单点阻塞而非环路死锁）；② 线程池队列满且发生**线程池饥饿死锁**（父任务占着工作线程调用子任务的 `get()`，而子任务还在队列里等空闲工作线程）；③ 活锁或无限自旋导致 CPU 飙高但业务不推进。

## 16. 虚拟线程与结构化并发

虚拟线程（Virtual Threads，**JEP 444**，JDK 21 正式发布）是 Java 近年最重大的并发升级。面试核心考三点：**底层 M:N 调度原理、与线程池的选型关系、Pinning 钉住问题**。

### 16.1 为什么需要虚拟线程

传统平台线程（Platform Thread）与操作系统内核线程 1:1 绑定：
- 默认栈空间约 1 MB，创建、销毁和上下文切换成本高，单机通常只能开几百到几千个；
- 面对高并发 IO 服务，过去不得不用“有限线程池 + 异步回调/响应式框架”，代码可读性差、堆栈难排查。

虚拟线程由 **JVM 直接调度**，栈帧按需分配在堆上（初始仅几百字节），可以轻松创建**十万甚至百万级**，让简单直观的“每请求一线程（Thread-per-request）”同步写法重新获得高并发吞吐。

### 16.2 M:N 调度原理：挂载与卸载

```text
虚拟线程（十万/百万级，JVM 调度）
      ↕  mount（挂载） / unmount（卸载）
载体线程（Carrier Thread，少量平台线程，默认由 ForkJoinPool 维护，约等于 CPU 核数）
```

- 当虚拟线程执行**阻塞 IO**（Socket 读写、JDBC 网络等待、`LockSupport.park()`、`Thread.sleep()`）时，JVM 会自动将其栈帧保存并从载体线程**卸载（unmount）**，载体线程立刻去执行其他就绪的虚拟线程；
- IO 就绪后，虚拟线程重新**挂载（mount）**到空闲载体线程继续执行。因此阻塞 IO 不再浪费宝贵的操作系统线程。

### 16.3 创建与使用（JDK 21+）

```java
import java.util.concurrent.*;

public class VirtualThreadDemo {
    public static void main(String[] args) throws Exception {
        // 方式 1：快速启动单个虚拟线程
        Thread vt = Thread.startVirtualThread(() -> System.out.println(Thread.currentThread()));
        vt.join();

        // 方式 2：每任务一个虚拟线程（生产最常用，try-with-resources 自动等待全部完成）
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> f1 = executor.submit(() -> "task-1");
            Future<String> f2 = executor.submit(() -> "task-2");
            System.out.println(f1.get() + ", " + f2.get());
        }

        // 方式 3：通过 Builder 指定名称前缀
        Thread named = Thread.ofVirtual().name("req-", 1).start(() -> {});
        named.join();
    }
}
```

### 16.4 Pinning（钉住）问题与演进

在 **JDK 21 ~ JDK 23** 中，如果虚拟线程在以下两种位置发生阻塞，它无法从载体线程卸载，会把底层的平台载体线程**钉住（Pinning）**：
1. 在 `synchronized` 代码块或方法内部发生阻塞（如做网络 IO 或 `sleep`）；
2. 在 JNI / native 方法内部发生阻塞。

一旦大量虚拟线程同时被钉住，有限的载体线程全部被占满，整个服务的并发吞吐会断崖式下跌。

**应对方案**：
- JDK 21~23 中，把可能发生 IO 阻塞的 `synchronized` 替换为 **`ReentrantLock`**（JUC 锁已完整适配虚拟线程卸载），并尽量缩小临界区；
- 启动参数加 `-Djdk.tracePinnedThreads=full` 排查线上钉住点；
- **JDK 24（[JEP 491](https://openjdk.org/jeps/491)）已彻底修复 `synchronized` 导致的钉住问题**，同步块内阻塞也能正常卸载载体线程。

下方演示可以切换运行时版本和阻塞位置，直观查看载体线程能否腾出来给下一批虚拟线程使用。

<!--lab:jc-carriers-->

### 16.5 虚拟线程最佳实践与选型对比

| 对比项 | 平台线程 + 线程池 | 虚拟线程 |
|---|---|---|
| 调度者 | 操作系统内核 | JVM |
| 数量级 | 百 / 千级 | 十万 / 百万级 |
| 是否需要池化 | **必须池化**复用 | **严禁池化**，用完即弃 |
| 阻塞 IO 表现 | 占用内核线程，需异步化 | 自动卸载，直接写同步代码 |
| 适用场景 | CPU 密集计算、天然并发上限控制 | **高并发 IO 密集型**（RPC、DB、HTTP 网关） |
| 并发限流方式 | 靠固定线程池大小 | 配合 `Semaphore` 限制下游并发度 |

**四条落地铁律**：
1. **不要池化虚拟线程**：创建几乎零成本，池化反而限制了并发能力。
2. **CPU 密集型不要用虚拟线程**：计算过程不阻塞，虚拟线程不会让 CPU 算得更快，反而多一层调度开销。
3. **保护下游靠 `Semaphore`**：虚拟线程瞬间能发出几万并发，如果不加 `Semaphore` 限流，会直接把数据库连接池或下游服务打崩。
4. **虚拟线程不解决线程安全**：原子性、可见性、有序性、死锁以及 `ThreadLocal` 清理规则依然完全适用；在百万级虚拟线程里滥用大对象 `ThreadLocal` 还会放大内存占用（优先关注 `ScopedValue`）。

### 16.6 结构化并发（Structured Concurrency）

传统线程池提交多个子任务后，父子任务生命周期脱钩：主任务超时取消或某个子任务失败时，其他子任务仍在后台白白空转（线程泄漏）。**结构化并发（`StructuredTaskScope`，JDK 21 起持续预览演进）**把并发子任务的生命周期严格绑定到当前词法作用域（`try-with-resources` 块）内：
- 任一子任务失败可自动取消其余兄弟任务（Fail-Fast）；
- 作用域退出前确保所有子任务已结束或取消，堆栈关系清晰可追踪。

### 16.7 面试追问

- **问：有了虚拟线程，线程池是不是可以彻底淘汰了？**
  - **答**：不会。第一，CPU 密集型任务依然适合固定大小的平台线程池（核数 + 1）；第二，线程池自带“限制最大并发数 + 有界队列背压”的治理能力，而虚拟线程本身不限流，遇到受限下游（数据库连接、第三方接口）仍需要结合 `Semaphore` 或传统连接池来保护。

## 17. 高并发实战与排查

这一章把全书知识收束到工程落地：容量估算、线上反模式、排查工具，以及一道串联跨书视角的真实超时故障复盘。

### 17.1 线程数估算与瓶颈识别

经验公式只是压测的**初始值**，绝不是终态：

| 任务类型 | 初始估算公式 | 核心说明 |
|---|---|---|
| CPU 密集型 | $\text{CPU 核数} + 1$ | 线程极少阻塞，多开只会增加上下文切换 |
| IO 密集型 | $\text{CPU 核数} \times (1 + \dfrac{T_{\text{wait}}}{T_{\text{compute}}})$ | 例如 8 核机器、单任务 90% 时间等 DB，初始约 $8 \times 10 = 80$ |
| 虚拟线程 | 每任务一个 + `Semaphore` 限下游 | IO 密集型直接切换模型，不再手算线程池大小 |

**关键认知：增加线程数不能突破下游硬上限**。如果数据库连接池只有 20 个连接，把业务线程池从 20 调到 200，多出来的 180 个线程只会全堵在等连接上，吞吐纹丝不动，延迟反而因为排队更久而上升。

下方演示可以按等待/计算比估算线程数并限制数据库连接上限，观察吞吐上界如何随瓶颈转移。

<!--lab:jc-capacity-->

### 17.2 队列积压与过载观测

线上过载时，只看“有没有触发拒绝”往往太晚——等队列彻底打满才告警，大量请求早已在队列里排到超时。判断系统是否进入过载，要看**到达速率（$\lambda$）与处理速率（$\mu$）的差值**，即队列长度的增长斜率：
- 只要 $\lambda > \mu$，队列就会线性增长，哪怕扩容慢了 3 秒，积压的存量任务也需要更长时间才能消化完；
- 监控线程池必须同时采集四个指标：**活跃线程数、队列当前长度、已完成任务数、拒绝次数**。

下方演示可以调整请求到达速率与扩容时机，观察队列斜率、积压消退时间和拒绝量的变化。

<!--lab:jc-backlog-->

### 17.3 高频编码反模式与自查清单

| 反模式 | 后果 | 正确做法 |
|---|---|---|
| `volatile int count; count++` | 丢更新（非原子） | `AtomicInteger` / `LongAdder` |
| 锁内做 RPC / 查库 | 持锁时间暴涨，吞吐崩塌 | 锁内只做内存读写，IO 移出临界区 |
| `Lock` 忘记在 `finally` 中 `unlock` | 异常路径永久死锁 | 严格 `lock(); try { ... } finally { unlock(); }` |
| 线上用 `Executors.newFixedThreadPool` / `CachedThreadPool` | 无界队列 OOM 或线程爆炸 | 手动 `new ThreadPoolExecutor`，有界队列 + 命名工厂 |
| 线程池中用 `ThreadLocal` 不清理 | 内存泄漏 + 用户数据串用 | `finally` 调 `remove()`，跨线程传递用 TTL |
| `wait()` 条件用 `if` 判断 | 虚假唤醒或条件失效 | 一律用 `while (!condition)` |
| `CompletableFuture` 不处理异常 / 混用 `commonPool` | 静默失败 / 拖垮全局池 | 显式传业务池，末端加 `exceptionally`/`handle` |

### 17.4 线上排查工具速查

| 工具 / 命令 | 核心用途 | 典型信号解读 |
|---|---|---|
| `jps -l` | 定位 Java 进程 PID | — |
| `jstack <pid>` / `jcmd <pid> Thread.print` | 导出全量线程栈 | 大量 `BLOCKED` 指向同一锁 → 锁竞争；末尾 `Found one Java-level deadlock` → 死锁 |
| `top -Hp <pid>` + `printf "%x\n" <tid>` | 定位 CPU 飙高的具体线程 | 把十六进制线程 ID 对照 `jstack` 的 `nid`，定位死循环或高频自旋 |
| `Arthas` (`thread -b` / `thread -n 5`) | 线上无侵入热诊断 | 一键找出阻塞其他线程最多的持锁线程或 CPU 最高的 Top 线程 |

---

### 工单 417 · 调用方超时以后，谁还在执行扣库存 {#case-417}

工单 417 中，用户提交了下单请求 `R417`，网关只愿意等待 100 ms。但在第 104 ms，工作线程才向数据库发出扣库存 SQL。研发在捕获 `TimeoutException` 后补了一行 `future.cancel(true)`，并准备直接给前端返回“下单失败，请重新下单”。

这个改动安全吗？**不安全**——它混淆了“调用方放弃等待”和“业务扣减真的没发生”。

#### 1. 看清取消的真实边界

假定网关通过线程池提交任务，工作线程持独立数据库连接执行更新：

```mermaid
sequenceDiagram
    participant C as 等待线程
    participant F as Future
    participant W as 工作线程
    participant D as 订单库
    C->>F: 限时等待 get(100ms)
    W->>D: 发出扣库存更新
    F-->>C: 抛出 TimeoutException
    C->>F: future.cancel(true)
    F-->>W: 发送 interrupt 信号
    D-->>W: 更新已执行完成
    W->>D: 提交或回滚
    Note over C,D: 调用方不能凭超时直接判失败，必须反查业务状态
```

无论是请求还在队列里、刚拿到连接、已经把 SQL 发给了数据库，还是数据库已经提交但回包慢了，调用方收到的都是同一个 `TimeoutException`。
- `future.cancel(true)` 只是改变本地 `Future` 状态，并尝试向工作线程发一次 `interrupt()`；
- 能否停下取决于任务是否响应中断；**数据库绝不会因为 JVM 里的 `Future` 被取消就自动回滚已发出的写操作**。

#### 2. 本地复现：“Future 已取消，但业务已记账”

将下面代码保存为 `LateCommit.java`，用 JDK 17+ 直接执行 `java LateCommit.java`。程序用三个 `CountDownLatch` 精确控制执行时序（不靠 `Thread.sleep` 碰运气），`ledger` 模拟外部数据库记账结果：

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class LateCommit {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        CountDownLatch sent = new CountDownLatch(1);
        CountDownLatch decide = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicInteger ledger = new AtomicInteger();
        try {
            Future<Integer> result = pool.submit(() -> {
                sent.countDown();
                boolean interrupted = false;
                try {
                    for (;;) {
                        try {
                            decide.await();
                            break;
                        } catch (InterruptedException ex) {
                            // 模拟已发往远端、无法靠本地中断撤销的外部写操作
                            interrupted = true;
                        }
                    }
                    return ledger.incrementAndGet();
                } finally {
                    if (interrupted) Thread.currentThread().interrupt();
                    finished.countDown();
                }
            });
            sent.await();
            try {
                result.get(1, TimeUnit.MILLISECONDS);
                throw new AssertionError("尚未允许完成");
            } catch (TimeoutException expected) {
                System.out.println("超时后 isDone=" + result.isDone());
            }
            System.out.println("cancel=" + result.cancel(true));
            decide.countDown();
            finished.await();
            System.out.println("已取消=" + result.isCancelled()
                    + " 已记账=" + ledger.get());
            try {
                result.get();
            } catch (CancellationException expected) {
                System.out.println("无法再从 Future 取回结果");
            }
        } finally {
            decide.countDown();
            pool.shutdownNow();
        }
    }
}
```

运行结果会稳定输出 **`已取消=true 已记账=1`**，随后再调 `result.get()` 会直接抛 `CancellationException`——本地 `Future` 已经认定取消，而外部账本却实打实多了一条扣减。如果此时前端换新订单号重试，就会造成**重复扣库存 / 重复扣款**。

下方演示可以在时间线上移动取消通知的时刻，对比 `Future` 状态与实际记账结果，以及在写库前检查取消信号后的区别。

<!--lab:jc-case-->

#### 3. 排队也会吃掉超时预算

很多超时并不是 SQL 慢，而是任务在线程池队列里排了太久。假设线程池只有 2 个工作线程，队列里已有 4 个任务（C、D、E、F），当前运行的 A、B 以及所有任务都稳定耗时 35 ms（远低于 100 ms 预算）：

| 时段 | 工作线程 1 | 工作线程 2 | `R417` 的位置 |
|---|---|---|---|
| 0–35 ms | A | B | 排在 C、D、E、F 之后 |
| 35–70 ms | C | D | 排在 E、F 之后 |
| 70–105 ms | E | F | 升到队首 |
| 105–140 ms | `R417` | 空闲 | **刚开始执行，调用方已在第 100 ms 超时** |

把队列从 4 扩大到 40 只会让更多“早就过期的尸体请求”在超时后才开始扣库存。工程上应在入口记录 `System.nanoTime()` 与总超时预算 `budgetNanos`，把截止时间传入任务，在**开始执行前、取连接前、发写 SQL 前**先检查剩余预算，已超时则直接放弃，绝不继续执行无效写操作（但仍不能替代数据库层的幂等唯一键）。

#### 4. 超时后的正确处理协议

| 可证实的状态 | 对用户展示 | 服务端正确动作 |
|---|---|---|
| 任务在入池前就被显式拒绝（如 `AbortPolicy`） | 提交未受理，请重试 | 限流保护，保留原请求号重试 |
| 已受理但超时，结果未知 | 订单确认中 | 用**原请求号**反查权威库，禁止自动换号重试 |
| 反查到同请求号已提交成功 | 展示原订单 | 返回原单号，杜绝二次扣减 |
| 确认无业务效果且过期任务已拦截 | 本次下单未成功 | 按业务规则允许重试或重新报价 |

选拒绝策略时也要配套考虑：用 `DiscardPolicy` 会让调用方拿到一个永远不会完成的 `Future`；用 `CallerRunsPolicy` 会把慢任务塞回网关 IO 线程导致入口雪崩。对于订单等强状态入口，**有界队列 + `AbortPolicy` 显式拒绝 + 请求号幂等反查**是最容易核实和兜底的组合。

复盘还差一块时间拼图：工作线程从入队到执行之间消失的那 60 ms，会不会是 JVM 发生了全局停顿？下一篇从 JVM GC 视角继续追查。

> **跨书实训 2 / 8**　[上一篇 · 机器很闲，订单线程为什么等了 60 毫秒](04-操作系统.md#case-417)　·　[下一篇 · 一张延迟曲线能给垃圾回收定责吗](03-JVM.md#case-417)

## 18. 高频自测题与参考资料

### 18.1 分主题 53 题自测表

先遮住右侧“一句话要点”自己口述一遍，再核对；能顺畅答出 80% 以上，并发基础就可以过关。

| 主题 | 高频问题 | 一句话要点 |
|---|---|---|
| 线程 | 创建线程的几种方式 | `Thread`/`Runnable`/`Callable`，本质都经由 `Runnable` 执行 |
| 线程 | 六种线程状态 | `NEW` / `RUNNABLE` / `BLOCKED` / `WAITING` / `TIMED_WAITING` / `TERMINATED` |
| 线程 | `sleep` 和 `wait` 区别 | `sleep` 不释放锁（`Thread` 静态）；`wait` 释放锁（`Object` 实例，需在锁内） |
| 线程 | 如何安全停止线程 | 协作式 `interrupt()` + 检查中断标志 + 捕获 `InterruptedException` 后恢复标志 |
| JMM | 并发三要素与根源 | 原子性（线程切换）、可见性（CPU 缓存）、有序性（指令重排） |
| JMM | `happens-before` 规则 | 程序序、监视器锁、`volatile`、`start`、`join`、中断、`final`、传递性 |
| JMM | `as-if-serial` 语义 | 允许重排序，但必须保证单线程执行结果不变 |
| `volatile` | `volatile` 保证什么 | 可见性 + 有序性，**不保证**复合操作原子性 |
| `volatile` | `volatile` 底层实现 | JMM 内存屏障（`StoreStore`/`StoreLoad`/`LoadLoad`/`LoadStore`），x86 写用 `lock` 前缀 |
| `volatile` | DCL 单例为何要 `volatile` | 禁止 `new` 的初始化与赋引用重排序，防暴露半成品对象 |
| `synchronized` | 锁的是什么 | 对象关联的 Monitor（实例方法锁 `this`，静态方法锁 `Class`） |
| `synchronized` | 锁升级与现代边界 | 经典：无锁→偏向（JDK 15 默认禁用）→轻量→重量；另含锁消除/锁粗化 |
| `synchronized` | 可重入原理 | Monitor 维护持有线程 `_owner` 与重入计数 `_recursions`（+1 / -1） |
| `synchronized` | `wait` 为何要在锁内且用 `while` | 防丢失唤醒；`while` 防虚假唤醒与条件被抢先改回 |
| CAS | CAS 原理 | CPU 原子指令（如 `cmpxchg`）比较并交换，失败自旋重试 |
| CAS | CAS 三大缺点 | 高竞争自旋烧 CPU、只能保单变量原子、ABA 问题 |
| CAS | ABA 怎么解决 | `AtomicStampedReference` 加版本号，或 `AtomicMarkableReference` |
| CAS | `LongAdder` 原理与取舍 | `base` + `Cell[]` 分段累加防热点与伪共享；写高吞吐，但 `sum()` 弱一致 |
| AQS | AQS 核心结构 | `volatile int state` + CLH 变体双向等待队列 + 模板方法 |
| AQS | 独占获取失败流程 | `tryAcquire` 失败 → `addWaiter` 入队 → 前驱是 `head` 再试 → `LockSupport.park` 挂起 |
| AQS | 独占与共享模式 | 独占仅一线程持有；共享允许多线程获取并传播唤醒（读锁、信号量、门闩） |
| AQS | `Condition` 原理 | 锁上的多条件单向等待队列，`signal` 将节点移回 AQS 同步队列争锁 |
| Lock | `ReentrantLock` vs `synchronized` | 手动 `finally` 释放、可中断、超时 `tryLock`、可选公平、多 `Condition` |
| Lock | 公平锁为什么吞吐低 | 严格 FIFO 禁插队，每次释放必触发唤醒与上下文切换 |
| Lock | 锁降级与锁升级 | 写锁→拿读锁→放写锁（支持，防写者插入）；读锁升级写锁会死锁（不支持） |
| Lock | `StampedLock` 乐观读 | 不加锁拿 `stamp`，先拷贝到局部变量再 `validate`，失败退化悲观读；不可重入 |
| 并发集合 | `ConcurrentHashMap` JDK 8 | 空桶 CAS 无锁插入，非空桶 `synchronized` 锁头节点，读无锁，协助扩容 |
| 并发集合 | 为何禁止 `null` 键值 | 并发下 `get(k) == null` 无法可靠区分“键不存在”与“值为 `null`” |
| 并发集合 | `CopyOnWriteArrayList` | 写时复制整份数组、读无锁快照；适合读极多写极少小列表 |
| 并发集合 | `BlockingQueue` 四组 API | 抛异常（`add`/`remove`）、特殊值（`offer`/`poll`）、阻塞（`put`/`take`）、超时 |
| 并发集合 | `SynchronousQueue` | 容量为 0，手递手直接交接，`CachedThreadPool` 底层队列 |
| 线程池 | 七个核心参数 | `core`、`max`、`keepAliveTime`、`unit`、`workQueue`、`threadFactory`、`handler` |
| 线程池 | 任务执行流程 | 核心线程 → 任务队列 → 救急线程 → 拒绝策略 |
| 线程池 | 四种拒绝策略 | `Abort`（抛异常）、`CallerRuns`（调用者执行）、`Discard`、`DiscardOldest` |
| 线程池 | 为何禁用 `Executors` | `Fixed`/`Single` 无界队列 OOM；`Cached`/`Scheduled` 最大线程 `MAX_VALUE` 线程爆炸 |
| 线程池 | 线程数初始估算 | CPU 密集：核数 + 1；IO 密集：核数 × (1 + 等待/计算)，最终压测校准 |
| 线程池 | 优雅关闭步骤 | `shutdown()` → `awaitTermination()` → 超时后 `shutdownNow()` |
| `ThreadLocal` | 底层存储位置 | 存在每个 `Thread` 自己的 `ThreadLocalMap` 中，key 为 `ThreadLocal` 对象 |
| `ThreadLocal` | 为何会内存泄漏 | Entry 的 key 是弱引用、value 是强引用，线程池核心线程不死导致 value 堆积 |
| `ThreadLocal` | 如何防泄漏与串数据 | 声明 `static final` 且在 `try-finally` 中强制调用 `remove()` |
| `ThreadLocal` | 线程池上下文传递 | `InheritableThreadLocal` 仅创建时拷贝不适用线程池，需用阿里 TTL |
| 工具类 | `CountDownLatch` vs `CyclicBarrier` | 一次性倒计数等事件 vs 可循环多轮互相等齐 |
| 工具类 | `Semaphore` 限流本质 | 限制**同时在途并发数**，不是直接限制 QPS 速率 |
| 异步 | `CompletableFuture` 默认池 | `ForkJoinPool.commonPool()`，生产跑阻塞 IO 必须传自定义线程池 |
| 异步 | `thenApply` vs `thenCompose` | 同步值转换（`map`） vs 扁平化串联下一个异步任务（`flatMap`） |
| 异步 | 异步异常怎么处理 | `exceptionally`（异常兜底）、`handle`（成败都处理）、`whenComplete`（只观察） |
| 死锁 | 四个必要条件 | 互斥、持有并等待、不可剥夺、循环等待 |
| 死锁 | 如何预防死锁 | 全局统一加锁顺序（首选）、`tryLock` 超时释放、缩小锁范围 |
| 死锁 | 线上如何排查 | `jps` + `jstack` 看 `deadlock` 与锁等待链，或 Arthas `thread -b` |
| 虚拟线程 | 虚拟线程本质 | JVM M:N 调度的百万级轻量线程，阻塞 IO 时自动卸载载体线程 |
| 虚拟线程 | 适用场景与禁忌 | 适合高并发 IO 密集；**不要池化**、CPU 密集无效、需 `Semaphore` 保护下游 |
| 虚拟线程 | Pinning 钉住问题 | JDK 21~23 中 `synchronized` 内阻塞会钉住载体线程（换 `ReentrantLock`；JDK 24 修复） |
| 实战 | 锁内做 IO 与超时的坑 | 锁内 IO 拖垮吞吐；`Future.cancel(true)` 不能回滚已发出的数据库写操作 |

### 18.2 考前 30 分钟速记

- **JMM**：原子性（切换）、可见性（缓存）、有序性（重排）；靠 `happens-before` 推导跨线程可见性。
- **`volatile`**：可见性 + 有序性，不保原子性；底层内存屏障，用于状态标志与 DCL 单例。
- **`synchronized`**：锁对象 Monitor，可重入、异常自动释放；JDK 15 起默认禁用偏向锁，配合 `while` 使用 `wait()`。
- **CAS 与 AQS**：CAS 硬件原子指令（自旋/单变量/ABA），高并发统计用 `LongAdder`；AQS = `volatile state` + CLH 队列 + 模板方法。
- **线程池**：先核心 → 再队列 → 再救急 → 最后拒绝；手动构造、有界队列、命名线程、优雅停机。
- **`ThreadLocal`**：数据在 `Thread` 自己身上，弱 key 强 value，线程池中必须 `finally remove()`，跨线程传递用 TTL。
- **虚拟线程**：JVM 调度、IO 阻塞自动卸载、用完即弃不池化，JDK 21~23 注意 `synchronized` 钉住（JDK 24 JEP 491 已修复）。

### 18.3 参考资料

- [JLS §17.4：Java Memory Model 与 happens-before](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4)
- [JEP 374：Disable and Deprecate Biased Locking](https://openjdk.org/jeps/374)
- [JEP 444：Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491：Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- 《Java 并发编程实战》（Brian Goetz 等）
- 《Java 并发编程的艺术》（方腾飞等）
- 《Effective Java》第 3 版第 11 章（并发）
- 阿里巴巴《Java 开发手册》并发处理规约
