# Java 并发编程：线程、锁、JMM 与高并发基础

> 这份笔记面向已经学完 Java 基础语法、准备校招与后端工程实践的读者。  
> 版本基准：以 **JDK 17 / 21** 为主线，涉及 JDK 8 源码经典实现（如 `synchronized` 偏向锁、AQS `waitStatus`、`ConcurrentHashMap`）以及 JDK 24/25 演进（如 JEP 491、`ScopedValue`）会明确标注版本差异。  
> 配套边界：操作系统内核调度与 IO 多路复用在《操作系统》《计算机网络》展开，对象内存布局与 GC 细节在《JVM》展开，本书聚焦 Java 层的内存模型、锁机制与 `java.util.concurrent`（JUC）源码和工程实践。

## 1. 怎么用这份笔记

- **先打通底层模型，再看工具源码**：第 3~5 章把线程状态、中断协议、JMM 硬件根源（Store Buffer / MESI）和 `volatile` 内存屏障讲透，后面读锁、CAS、AQS 和并发容器才不会靠死记硬背。
- **重点精读核心源码与反例**：第 6~12 章是校招面试和线上故障最高发的区域。读到 `synchronized` Mark Word、AQS 队列、`ConcurrentHashMap` 协助扩容、`ThreadPoolExecutor` 状态位和 `ThreadLocalMap` 线性探测时，务必跟着注释走一遍关键路径。
- **动手验证而非脑补交错**：文中嵌入了 32 处交互实验与 1 处锁升级可视化，所有独立代码示例均基于标准 JDK，无第三方依赖，保存为对应类名即可直接 `java Xxx.java` 运行。多线程 bug 靠直觉很容易判断错，拿反例和实验说话最稳妥。
- **面试前按需速查**：第 17 章汇总容量估算公式、高频反模式、线上排查命令与跨书实战工单，第 18 章整理了 53 道高频自测题与 30 分钟速记清单。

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

校招 Java 后端面试中，并发几乎是必考且最容易拉开差距的板块。面试官并不关心你背了多少个类名，而关心三件事：**这段代码为什么会在多线程下出错、底层机制怎么保证它不出错、线上高并发场景该怎么权衡取舍**。

### 2.1 本书覆盖的高频考点

| 主题 | 大厂高频考点 | 面试权重 |
|---|---|---|
| 线程基础 | 创建方式、6 种状态、中断机制、`sleep` vs `wait` | ★★★ |
| JMM | 原子性/可见性/有序性、Store Buffer 重排、`happens-before`、`final` 逸出 | ★★★★ |
| `volatile` | 可见性与有序性、内存屏障、DCL 单例、与 `synchronized` 对比 | ★★★★ |
| `synchronized` | Mark Word 位布局、轻量级锁 Lock Record、ObjectMonitor 队列、锁消除/粗化 | ★★★★★ |
| CAS | `cmpxchg` 原理、ABA 栈反例、`AtomicStampedReference`、`LongAdder` | ★★★★ |
| AQS | `state`、CLH 队列、`addWaiter`/`enq` 尾插与反向唤醒、`ConditionObject` | ★★★★★ |
| Lock 家族 | `ReentrantLock` 公平/非公平、`ReentrantReadWriteLock` 降级、`StampedLock` | ★★★ |
| 并发集合 | `ConcurrentHashMap` JDK 8 源码与协助扩容、`BlockingQueue` 家族、COW | ★★★★★ |
| 线程池 | `ctl` 位运算、`execute`→`runWorker`→`getTask`、`Worker` 继承 AQS、优雅停机 | ★★★★★ |
| `ThreadLocal` | `ThreadLocalMap` 开放寻址、内存泄漏链路、线程池传参、`ScopedValue` | ★★★★ |
| 并发工具类 | `CountDownLatch`、`CyclicBarrier`、`Semaphore`、`Phaser`、`Exchanger` | ★★★ |
| 异步编程 | `CompletableFuture` 链路与异常传播、`ForkJoinPool` 工作窃取 | ★★★ |
| 死锁与活锁 | 四必要条件、`tieLock` 破序、`jstack` 转储排查、线程池饥饿死锁 | ★★★★ |
| 虚拟线程 | `Continuation` 与堆上 `StackChunk`、Pinning 根因与 JEP 491、`StructuredTaskScope` | ★★★★ |

### 2.2 知识体系图

```mermaid
flowchart TD
    root["Java 并发编程"] --> a["内存模型 JMM"]
    root --> b["锁与同步机制"]
    root --> c["JUC 容器与工具"]
    root --> d["线程池与异步编排"]
    root --> e["新特性与线上排查"]
    a --> a1["三大特性 / Store Buffer / happens-before"]
    a --> a2["volatile / 内存屏障 / final 语义"]
    b --> b1["synchronized / Mark Word / ObjectMonitor"]
    b --> b2["CAS / ABA / LongAdder"]
    b --> b3["AQS / ReentrantLock / RWLock / StampedLock"]
    c --> c1["ConcurrentHashMap / CopyOnWrite"]
    c --> c2["BlockingQueue / ThreadLocal / ScopedValue"]
    d --> d1["ThreadPoolExecutor / Worker / FutureTask"]
    d --> d2["CompletableFuture / ForkJoinPool"]
    e --> e1["虚拟线程 / Continuation / Pinning / 结构化并发"]
    e --> e2["死锁 / 活锁 / 容量估算 / jstack"]
```

### 2.3 并发与并行的核心边界

很多并发 bug 并不是“多核同时跑”才会出现，**单核 CPU 靠时间片轮转（并发）一样会出错**。比如经典的“先检查再执行（Check-Then-Act）”：

| 时刻 | 请求 A | 重试请求 B | 数据库/余额 |
|---|---|---|---|
| t1 | 查询订单未扣款 | — | 余额 100 |
| t2 | 时间片切出 | 查询订单未扣款 | 余额 100 |
| t3 | — | 扣款 100 并落库 | 余额 0 |
| t4 | 恢复执行，扣款 100 并落库 | — | 余额 -100（超扣） |

即便每一步读写本身都是合法的，把“查”和“改”拆开就会暴露竞态窗口。因此分析任何并发设计，都要先问清四件事：
1. **安全性（Safety）**：共享状态的不变量会不会被交错打破？（互斥、原子性）
2. **活性（Liveness）**：线程会不会死锁、活锁或永久饥饿？
3. **可见性与有序性**：一个线程写完的数据，另一个线程凭什么一定能看到完整的新值？
4. **资源边界**：在途任务数、队列长度、连接数有没有上限？超时取消后后台还在不在占资源？

### 2.4 面试追问

- **问：并发编程的核心矛盾是什么？**
  - **答**：多线程共享同一份可变数据时，硬件与编译优化会引入三类问题：线程切换打断复合操作导致**原子性**破坏；CPU 多级缓存与写缓冲导致**可见性**缺失；编译器与处理器乱序执行导致**有序性**破坏。Java 并发工具围绕这三点分层解决：`volatile` 解决可见性与有序性，CAS 原子类解决单变量无锁原子性，`synchronized` / `Lock` 三者全解决，而 `ThreadLocal` / 不可变对象则通过“避免共享”或“禁止修改”从源头消除竞争。

---

## 3. 线程基础：创建、状态与中断

在深入内存模型和锁之前，必须先把线程的启动方式、六种生命周期状态以及协作式中断协议彻底理清。线上看 `jstack` 日志时，判断线程卡在什么环节全靠这一章的基本功。

### 3.1 创建线程的三种方式与本质

```java
import java.util.concurrent.*;

public class ThreadCreateDemo {
    public static void main(String[] args) throws Exception {
        // 1. 继承 Thread：任务逻辑和线程载体耦合，且 Java 单继承受限，不推荐
        Thread t1 = new Thread("ext-worker") {
            @Override
            public void run() {
                System.out.println("extends Thread: " + getName());
            }
        };
        t1.start();

        // 2. 实现 Runnable：任务与执行载体解耦，可交给 Thread 或线程池复用（推荐）
        Thread t2 = new Thread(() ->
                System.out.println("Runnable: " + Thread.currentThread().getName()), "run-worker");
        t2.start();

        // 3. Callable + FutureTask：支持返回值和抛出受检异常
        FutureTask<Integer> task = new FutureTask<>(() -> {
            Thread.sleep(50);
            return 42;
        });
        Thread t3 = new Thread(task, "calc-worker");
        t3.start();
        System.out.println("Callable result = " + task.get()); // 阻塞直到计算完成
    }
}
```

所谓“三种方式”，本质上拆解的是三个不同职责：**工作内容**（`Runnable` / `Callable`）、**执行载体**（`Thread` / 线程池）、**结果交接凭证**（`FutureTask`）。`FutureTask` 实现了 `RunnableFuture`，既能作为 `Runnable` 交给线程跑，又能作为 `Future` 让调用方 `get()` 取结果。

**两个高频易错点**：
- 直接调用 `t.run()` **不会启动新线程**，只是在当前调用栈里当普通方法同步执行；只有调用 `t.start()` 才会向 JVM / 操作系统申请新执行流。
- 同一个 `Thread` 实例只能调用一次 `start()`，无论线程正在运行还是已经 `TERMINATED`，再次调用都会抛出 `IllegalThreadStateException`。

### 3.2 线程的六种状态与转换

`Thread.State` 枚举严格定义了 Java 线程的 6 种状态：

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNABLE: start()
    RUNNABLE --> BLOCKED: 竞争 synchronized 监视器失败
    BLOCKED --> RUNNABLE: 获得监视器锁
    RUNNABLE --> WAITING: wait() / join() / LockSupport.park()
    WAITING --> RUNNABLE: notify / 目标线程结束 / unpark
    WAITING --> BLOCKED: wait 唤醒后重新竞争 synchronized 锁
    RUNNABLE --> TIMED_WAITING: sleep(ms) / wait(ms) / join(ms) / parkNanos
    TIMED_WAITING --> RUNNABLE: 超时或提前唤醒
    TIMED_WAITING --> BLOCKED: wait(ms) 醒来后重新竞争 synchronized 锁
    RUNNABLE --> TERMINATED: run() 返回或未捕获异常
```

| 状态 | 进入条件 | 常见栈顶方法 | 离开条件 |
|---|---|---|---|
| `NEW` | `new Thread(...)` 之后、`start()` 之前 | 无 | 调用 `start()` |
| `RUNNABLE` | 可运行（合并了 OS 层的 `Running` 和 `Ready`，阻塞在传统 Socket IO 时在 JVM 视角也常显示为 `RUNNABLE`） | 业务代码 / `socketRead0` | 抢锁失败、等待、结束 |
| `BLOCKED` | **特指**竞争 `synchronized` 监视器失败（包括 `wait()` 醒来后重入监视器） | `waiting to lock <0x...>` | 获得监视器锁 |
| `WAITING` | 无超时主动挂起 | `Object.wait` / `Unsafe.park` / `Thread.join` | `notify` / `unpark` / 中断 / 目标线程结束 |
| `TIMED_WAITING` | 带超时主动挂起 | `Thread.sleep` / `Object.wait(ms)` / `Unsafe.park(nanos)` | 到时、唤醒或中断 |
| `TERMINATED` | 执行完毕或未捕获异常退出 | 无 | 不可逆 |

**排查线上故障时极易混淆的一点**：
- 等 `synchronized` 锁，线程状态是 **`BLOCKED`**；
- 等 `ReentrantLock` / `Semaphore` / `CountDownLatch`（底层走 AQS 的 `LockSupport.park()`），线程状态是 **`WAITING`** 或 **`TIMED_WAITING`**。

如果只盯着 `jstack` 里的 `BLOCKED` 数目看，就会完全漏掉 `ReentrantLock` 造成的锁竞争！

| 方法 | 是否需先持锁 | 挂起期间释放锁吗 | 唤醒/返回条件 |
|---|---|---|---|
| `Thread.sleep(ms)` | 不需要 | **不释放任何锁** | 时间到、被中断 |
| `obj.wait()` | **必须持有 `obj` 的监视器** | **释放 `obj` 的全部重入层数**（其他锁不释放） | `notify`/`notifyAll`、超时、中断、虚假唤醒（醒后须重新抢锁） |
| `t.join()` | 调用方无需预先持锁 | 底层在 `t` 上 `wait`，**不释放调用方持有的其他业务锁** | `t` 终止、超时、中断 |
| `LockSupport.park()` | 不需要 | **不释放任何锁** | `unpark` 许可、中断、虚假返回 |

注意 `Thread.sleep()` 是静态方法，哪怕写成 `worker.sleep(100)`，睡的依然是**当前调用线程**。

<!--lab:jc-states-->

### 3.3 中断机制：协作式取消与三道关口

Java 早已废弃 `Thread.stop()`，因为强行杀死线程会立刻释放它持有的所有监视器锁，把刚改到一半的共享数据暴露给其他线程，造成难以察觉的数据损坏。

Java 采用**协作式中断（Cooperative Interruption）**：外部发信号，目标线程自己决定何时安全停下并清理现场。

```java
import java.util.concurrent.BlockingQueue;

public class InterruptConsumer {
    static void consumeLoop(BlockingQueue<Runnable> queue) {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Runnable task = queue.take(); // 阻塞点：响应中断并抛 InterruptedException
                task.run();
            }
        } catch (InterruptedException e) {
            // 关键：抛 InterruptedException 时 JVM 已把中断标志清为 false
            // 当前方法无法继续向上 throws 时，必须重新置位，让上层感知取消
            Thread.currentThread().interrupt();
        } finally {
            // 释放本消费者独占的本地资源
        }
    }
}
```

三个核心方法的区别必须背熟：

| 方法 | 作用 | 是否清除中断标志 |
|---|---|---|
| `t.interrupt()` | 将目标线程中断标志置为 `true`；若其正阻塞在 `sleep`/`wait`/`join`/`take` 等可中断方法上，唤醒并抛出 `InterruptedException` | **抛出 `InterruptedException` 时会被清除为 `false`** |
| `t.isInterrupted()` | 实例方法，查询目标线程的中断状态 | **不清除** |
| `Thread.interrupted()` | 静态方法，查询**当前线程**的中断状态并将其重置为 `false` | **清除** |

**不同同步原语对中断的响应差异**（面试高频细节）：
- **`synchronized` 抢锁**：**不响应中断**，就算被 `interrupt()` 了，线程依然死等在 `BLOCKED` 状态，直到拿到锁后才带着 `true` 标志继续执行。
- **`LockSupport.park()`**：响应中断立即返回，但**不抛 `InterruptedException`**，也**不清除**中断标志。AQS 正是利用这一点在 `acquireQueued` 中自己决定吞下还是抛异常。
- **`lock.lockInterruptibly()` / `latch.await()`**：入口即检查中断，若中断标志已为 `true`，即使锁当前空闲或门闩已开，也会直接抛出 `InterruptedException` 并清标志。

<!--lab:jc-interrupt-->

### 3.4 守护线程与退出边界

调用 `t.setDaemon(true)`（必须在 `start()` 之前）把线程标记为守护线程。JVM 退出的条件是**所有非守护线程（用户线程）全部结束**；此时守护线程会被直接终止，**其 `finally` 块不保证执行**。因此不要在守护线程里放文件刷盘、数据库连接关闭或业务状态落库等必须完成的收尾工作。

### 3.5 面试追问

- **问：`sleep` 和 `wait` 的区别？**
  - **答**：① 所属类不同：`sleep` 是 `Thread` 的静态方法，`wait` 是 `Object` 的实例方法；② 锁行为不同：`sleep` 抱着锁睡不释放锁，`wait` 会释放当前监视器对象的全部重入锁；③ 调用条件不同：`wait` 必须在 `synchronized` 块内调用（否则抛 `IllegalMonitorStateException`），`sleep` 随处可调；④ 唤醒方式不同：`sleep` 到时自动醒，`wait` 需其他线程 `notify`/`notifyAll`（或超时/中断）唤醒并重新竞争锁。
- **问：捕获 `InterruptedException` 后为什么不能空 `catch`？**
  - **答**：JVM 抛出 `InterruptedException` 时已经把线程的中断标志复位成了 `false`。如果空 `catch` 吞掉异常又不恢复标志，外层循环条件 `!isInterrupted()` 会读到 `false`，导致取消请求彻底丢失、线程停不下来。正确做法要么继续向上 `throws InterruptedException`，要么在 `catch` 中调用 `Thread.currentThread().interrupt()` 恢复标志并退出。

---

## 4. 并发三要素与 Java 内存模型

多线程代码为什么会出现“明明写着 `stop = true`，另一个线程却死循环停不下来”以及“两线程各自先写后读，居然同时读到 0”？这一章从硬件缓存、Store Buffer 和 JIT 优化出发，把 JMM 的底层来龙去脉讲透。

### 4.1 并发问题的三大根源

| 要素 | 底层根源 | 典型翻车现场 | 解决手段 |
|---|---|---|---|
| **原子性** | 线程时间片切换 | `count++`（读→加1→写回）被交错打断，计数少算 | `synchronized`、`Lock`、CAS 原子类 |
| **可见性** | CPU 多级缓存、写缓冲、JIT 寄存器提升 | 线程 A 改了 `stop = true`，线程 B 的死循环一直读到 `false` | `volatile`、`synchronized`、`Lock`、`final` |
| **有序性** | 编译器指令重排、CPU 乱序执行、Store Buffer | 双线程先写后读同时读到 0；DCL 单例读到半成品对象 | `volatile`、`synchronized`、`final` |

**先看一个可以直接跑出死循环的可见性反例（JIT 提升）**：

```java
public class VisibilityLoopDemo {
    // 不加 volatile：JIT 编译后极易把 stop 提升到寄存器，导致死循环
    private static boolean stop = false;

    public static void main(String[] args) throws Exception {
        Thread worker = new Thread(() -> {
            long count = 0;
            while (!stop) {
                count++;
                // 注意：循环内不能放 System.out.println，因为 println 内部有 synchronized，
                // 会顺带建立内存屏障导致现象消失
            }
            System.out.println("worker stopped, count = " + count);
        });
        worker.start();

        Thread.sleep(200); // 给足够时间让 C2 JIT 将循环热点编译为本地机器码
        stop = true;
        System.out.println("main set stop = true");
    }
}
```

在标准 HotSpot（Server 模式）下运行这段代码，你会看到控制台打印完 `main set stop = true` 后**程序卡死永不退出**。原因在于：
1. `worker` 跑了 200ms 达到热点阈值后，C2 即时编译器发现循环体内没有任何代码修改 `stop`，也无任何同步边界，于是按单线程 `as-if-serial` 规则把 `while (!stop)` 优化成了 `if (!stop) { while (true) { count++; } }`（循环外提 / 寄存器缓存）。
2. 主线程把 `stop` 改成 `true` 刷到主内存后，`worker` 压根不再重新读取内存。
3. 给 `stop` 加上 `volatile` 后，JIT 禁止将 `stop` 的读取提升出循环，每次迭代都保证能观察到最新写，`worker` 会立刻退出。

### 4.2 JMM 抽象模型与硬件映射

JMM（Java Memory Model，定义于 JLS §17.4）并不是物理内存结构，而是一套**屏蔽 x86（强有序）与 ARM（弱有序）硬件差异的并发访问规范**，规定“一个线程对共享变量的写，在什么条件下必须对另一个线程可见”。

```text
线程 A ── 本地工作内存（抽象：CPU 寄存器 / L1-L2 缓存 / Store Buffer）──┐
                                                                      ├── 主内存（共享变量）
线程 B ── 本地工作内存（抽象：CPU 寄存器 / L1-L2 缓存 / Store Buffer）──┘
```

- **共享变量**（实例字段、静态字段、数组元素）逻辑上存于主内存；**局部变量、方法参数、异常处理器参数**属于线程私有栈帧，不存在跨线程可见性问题（但局部引用指向的堆对象本身可以是共享的）。
- **别把 JMM 和 JVM 运行时数据区混为一谈**：堆/栈/方法区回答“对象存在哪”；JMM 回答“跨线程读操作能看到哪一次写”。

### 4.3 硬件深挖：Store Buffer 如何导致 `r1 == 0 && r2 == 0`

看下面这个经典的“先写后读”双线程程序（初始 `x = 0, y = 0`，均为普通 `int`）：

```java
// 线程 1（运行在 Core 0）         // 线程 2（运行在 Core 1）
x = 1;                            y = 1;
r1 = y;                           r2 = x;
```

直觉上，不管两个线程怎么交错，总有一方先执行写操作，似乎不可能出现 `r1 == 0 && r2 == 0`。但实际上，**哪怕是在强有序的 x86 CPU 上，不加 `volatile` 也会稳定跑出 `r1 == 0 && r2 == 0`**！

**为什么连 MESI 缓存一致性协议都拦不住？因为 Store Buffer（写缓冲）！**

现代 CPU 为了避免写缓存时苦等其他核回复 Invalidate Ack（失效确认），在 CPU 核心与 L1 Cache 之间塞了一块异步的 **Store Buffer**：

```text
Core 0 ──▶ [Store Buffer 0] ──▶ [L1 Cache 0] ──┐
                                                ├── 总线 / MESI 一致性协议 ──▶ 主内存
Core 1 ──▶ [Store Buffer 1] ──▶ [L1 Cache 1] ──┘
```

逐步追踪一次硬件级 `r1 == 0 && r2 == 0` 的完整过程：

| 步序 | Core 0（线程 1） | Store Buffer 0 | Core 1（线程 2） | Store Buffer 1 | L1 Cache / 主内存状态 |
|---|---|---|---|---|---|
| 1 | 执行 `x = 1`，缓存行不在独享态，写入 Store Buffer 0 并发出 Read Invalidate 消息，**不等回复直接继续** | `x = 1` | 执行 `y = 1`，同样写入 Store Buffer 1 并发出 Read Invalidate，**直接继续** | `y = 1` | 两核 L1 中仍为 `x=0, y=0` |
| 2 | 执行 `r1 = y`：先查 Store Buffer 0（没有 `y`），再读 L1 Cache 0 中的 `y` → **读到 `0`** | `x = 1` | 执行 `r2 = x`：先查 Store Buffer 1（没有 `x`），再读 L1 Cache 1 中的 `x` → **读到 `0`** | `y = 1` | `r1 = 0`, `r2 = 0` |
| 3 | 收到 Ack，把 Store Buffer 0 的 `x = 1` 刷入 L1 Cache 0 | 空 | 收到 Ack，把 Store Buffer 1 的 `y = 1` 刷入 L1 Cache 1 | 空 | 最终主内存 `x=1, y=1`，但错账已成 |

从外部视角看，就等价于每个线程的“读操作”被重排到了“写操作”前面（Store-Load 重排序）。除了硬件 Store Buffer（以及 ARM 上的 Invalidate Queue），JIT 编译器在单线程 `as-if-serial` 语义下也可以合法地把互不依赖的 `x = 1` 和 `r1 = y` 交换顺序。

下面这段可运行代码在本地几秒内就能实测抓到 `r1 == 0 && r2 == 0`：

```java
public class ReorderDemo {
    private static int x = 0, y = 0;
    private static int r1 = 0, r2 = 0;

    public static void main(String[] args) throws Exception {
        for (int i = 1; ; i++) {
            x = 0; y = 0; r1 = 0; r2 = 0;
            Thread t1 = new Thread(() -> { x = 1; r1 = y; });
            Thread t2 = new Thread(() -> { y = 1; r2 = x; });
            t1.start(); t2.start();
            t1.join();  t2.join();
            if (r1 == 0 && r2 == 0) {
                System.out.println("第 " + i + " 次迭代捕获重排: r1=0, r2=0");
                break;
            }
        }
    }
}
```

把 `x` 和 `y` 改为 `volatile` 后，`volatile` 写后的 `StoreLoad` 屏障会强制把 Store Buffer 刷空到缓存并通过一致性协议同步，再允许后续读操作执行，从而彻底杜绝 `r1 == 0 && r2 == 0`。

<!--lab:jc-orders-->

### 4.4 happens-before 八条规则与实例

开发者不可能每次写并发代码都去推演 Store Buffer 和汇编屏障。JMM 提供了更高层的逻辑契约——**happens-before（先行发生）**。

> **定义**：如果操作 A happens-before 操作 B（记作 `A → B`），JMM 保证 **A 的执行结果对 B 可见**，且逻辑上 A 排在 B 之前。注意这不意味着物理时间上禁止重排，只要最终可观察效果与 `A → B` 一致即可。

JLS §17.4.5 规定了 8 条核心规则，每条都必须结合代码理解其边界：

1. **程序顺序规则（Program Order）**  
   同一线程内，按控制流顺序前面的操作 happens-before 后面的操作。  
   *例子*：`int a = 1; int b = a + 1;` 中写 `a` → 读 `a`。跨线程则完全不成立。

2. **监视器锁规则（Monitor Lock）**  
   对**同一个**监视器的 `unlock` happens-before 后续对它的 `lock`。  
   *例子*：线程 A 在 `synchronized (lock)` 里写 `x = 10` 后退出；线程 B 随后进入 `synchronized (lock)`，必然看到 `x == 10`。如果两方锁的不是同一个对象实例，这条边就不存在。

3. **volatile 变量规则**  
   对一个 `volatile` 变量的写 happens-before 后续对**同一个** `volatile` 变量的读。  
   *例子*：线程 A 写 `data = 42; ready = true;`（`ready` 为 `volatile`）；线程 B 读到 `ready == true` 后再读 `data`，必为 `42`。

4. **线程启动规则（Thread Start）**  
   线程 A 调用 `t.start()` 之前的所有操作 happens-before 线程 `t` 内的任何操作。  
   *例子*：主线程设置 `config = "v2"` 后调用 `worker.start()`，`worker` 内一定能看到 `"v2"`。但 `start()` 之后主线程再改 `config`，不在这条保障内。

5. **线程终止规则（Thread Termination）**  
   线程 `t` 内的所有操作 happens-before 其他线程从 `t.join()` 成功返回（或通过 `t.isAlive() == false` 确认其终止）。  
   *例子*：`worker` 计算完 `result = 99` 退出，主线程 `worker.join()` 返回后直接读普通变量 `result` 必为 `99`。注意**带超时的 `join(100)` 到点返回不算终止**。

6. **线程中断规则（Thread Interruption）**  
   线程 A 调用 `t.interrupt()` happens-before 线程 `t` 检测到这次中断（抛出 `InterruptedException` 或 `isInterrupted()` 返回 `true`）。  
   *例子*：主线程先写 `cancelReason = "timeout"` 再调 `worker.interrupt()`，`worker` 捕获中断后能安全读到 `cancelReason`。

7. **对象终结规则（Finalizer）**  
   一个对象的构造器执行结束 happens-before 它的 `finalize()` 方法开始（历史规则，现代 Java 已废弃 `finalize()`，不要依赖它管理资源）。

8. **传递性（Transitivity）**  
   若 `A → B` 且 `B → C`，则 `A → C`。

把规则 1、3、8 串起来，就是最常用的**安全发布链**：

```mermaid
flowchart LR
    subgraph 线程 A
        W["(1) data = 42 (普通写)"] --> V["(2) ready = true (volatile 写)"]
    end
    subgraph 线程 B
        R["(3) if (ready) 为 true (volatile 读)"] --> S["(4) use(data) 必见 42"]
    end
    V -->|"volatile 规则"| R
```

- `(1) → (2)`（程序顺序）
- `(2) → (3)`（`volatile` 规则）
- `(3) → (4)`（程序顺序）
- 由传递性得出 `(1) → (4)`，因此即便 `data` 是普通变量，线程 B 也必然读到 `42`。

此外，`java.util.concurrent` 包的容器和工具也在文档中提供了等价的 happens-before 边：向 `BlockingQueue` 放入元素前的写 → 另一线程取出该元素后的读；`CountDownLatch.countDown()` 前的写 → `await()` 成功返回后的读；`Executor.submit()` 前的写 → 任务开始执行；任务完成前的写 → `Future.get()` 成功返回。

<!--lab:jc-publish-->

### 4.5 final 字段的内存语义与 `this` 逸出反例

`final` 在 JMM（JLS §17.5）中享有特殊的构造期冻结语义：
1. **写 `final` 重排序规则**：JMM 禁止编译器把 `final` 字段的写重排到构造器之外（在构造器返回前插入 `StoreStore` 屏障）。
2. **读 `final` 重排序规则**：初次读包含 `final` 字段的对象引用，与随后初次读该 `final` 字段之间不能重排序。

**只要对象在构造器内“正确构造”（即没有让 `this` 引用逸出）**，那么即使其他线程通过没有同步的普通共享变量拿到了该对象引用，也保证能看到构造器里赋好的 `final` 字段值（以及通过 `final` 引用在构造器内初始化好的数组/对象元素）。

**反例：构造器中让 `this` 逸出，彻底破坏 `final` 保障**：

```java
public class FinalEscapeDemo {
    final int value;
    static FinalEscapeDemo published;

    public FinalEscapeDemo() {
        // 致命错误：在 final 字段赋值前就把 this 发布到了共享静态变量
        published = this;
        // 即使把 published = this 写在 value = 42 后面，
        // 只要仍在构造器内部，编译器依然可能将其重排到 value = 42 之前！
        this.value = 42;
    }

    // 另一线程可能读到 published != null，但 published.value == 0！
    static void reader() {
        FinalEscapeDemo obj = published;
        if (obj != null) {
            System.out.println(obj.value); // 合法地可能输出 0
        }
    }
}
```

工程中常见的隐蔽 `this` 逸出包括：在构造器里启动新线程（内部类隐式持有外部 `this`）、在构造器里把 `this` 注册到全局监听器/事件总线。正确做法是用**私有构造器 + 静态工厂方法**，先完成构造再对外注册或启动线程。

另外注意：`final` 只保证构造器内初始化的可见性，不保证普通非 `final` 兄弟字段的可见性，也不能冻结 `final` 引用所指向集合后续被修改的内容。

### 4.6 面试追问

- **问：JMM 和 JVM 运行时数据区有什么区别？**
  - **答**：维度完全不同。JVM 运行时数据区讲物理/逻辑内存分区（堆、虚拟机栈、元空间、程序计数器）；JMM 是并发读写规范，通过主内存/工作内存抽象和 happens-before 规则，回答“多线程并发读写时什么情况下保证可见和有序”。
- **问：为什么 `r1 == 0 && r2 == 0` 在强有序的 x86 机器上也会出现？**
  - **答**：x86 虽然禁止 LoadLoad、LoadStore、StoreStore 重排，但允许 **StoreLoad 重排**。原因是每个核心都有异步的 **Store Buffer**：Core 0 把 `x = 1` 放进 Store Buffer 后不等刷入缓存就继续读 L1 里的 `y`（得到 0），Core 1 同理把 `y = 1` 放进自己的 Store Buffer 后读 `x`（得到 0）。加 `volatile` 后会插入 `StoreLoad` 屏障（x86 上通常为 `lock` 前缀指令），强迫刷空 Store Buffer 才能继续读。

---

## 5. volatile 深入

`volatile` 是 Java 中最轻量的同步关键字。面试常考三个问题：它到底保证什么、底层靠什么实现、为什么 DCL 单例少不了它。

### 5.1 volatile 的两条语义与一条边界

`volatile` 保证两件事：
1. **可见性**：写 `volatile` 后新值会及时刷出到共享缓存/主内存，并让其他核的对应缓存行失效；后续读 `volatile` 必然看到最新值（且借助 happens-before 传递性，写之前的普通写也一并可见）。
2. **有序性**：禁止特定方向的指令重排序。

它**不保证复合操作的原子性**：`volatile int count = 0; count++` 在字节码层面是 `getstatic`（读）→ `iconst_1; iadd`（加 1）→ `putstatic`（写回）三条独立指令。两个线程可以同时读到 `0`，各自算出 `1` 再写回，白白丢掉一次更新。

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
                    count++; // 非原子：读-改-写三步可被线程切换打断
                }
                done.countDown();
            }).start();
        }
        done.await();
        System.out.println("预期 100000，实际 = " + count); // 通常远小于 100000
    }
}
```

同样容易踩坑的还有“多个 `volatile` 字段联合约束”。比如配置热更新同时维护 `volatile int timeout = 100` 和 `volatile int retries = 2`，要改成 `timeout = 300, retries = 0`（总预算仍为 300ms）。读者完全可能在两次写入之间读到 `timeout=300, retries=2`，拼出从未审批过的 900ms 组合！正确做法是把关联字段打包进**不可变对象（如 `record Rule(int timeout, int retries)`）**，只用**一个 `volatile Rule current`** 整体替换引用，读者一次读入局部变量快照。

<!--lab:jc-increment-->

### 5.2 内存屏障与底层硬件实现

为了落地 JMM 的有序性与可见性，JVM 规范定义了四种抽象内存屏障，并给出了保守插入策略：

| 屏障类型 | 指令序列示例 | 约束效果 |
|---|---|---|
| `LoadLoad` | `Load1; LoadLoad; Load2` | 确保 `Load1` 数据装载先于 `Load2` 及后续装载 |
| `StoreStore` | `Store1; StoreStore; Store2` | 确保 `Store1` 数据刷出对其他核可见先于 `Store2` |
| `LoadStore` | `Load1; LoadStore; Store2` | 确保 `Load1` 装载先于 `Store2` 刷出 |
| `StoreLoad` | `Store1; StoreLoad; Load2` | **全能屏障（开销最大）**：确保 `Store1` 刷空写缓冲并对所有核可见，先于 `Load2` 及后续装载 |

JMM 保守插入策略：
- 每个 `volatile` **写**之前插 `StoreStore`，之后插 `StoreLoad`；
- 每个 `volatile` **读**之后插 `LoadLoad` 和 `LoadStore`。

**实际落到硬件上的指令（以 HotSpot 为例）**：
- **x86-64（TSO 强有序）**：硬件天然保证 `LoadLoad`、`LoadStore`、`StoreStore`，因此 `volatile` 读几乎**零额外指令**；`volatile` 写只需在后面补一条 `StoreLoad`——HotSpot 使用 `lock addl $0x0, (%rsp)`（对栈顶加 0 的空操作，借 `lock` 前缀触发硬件锁总线/锁缓存行、刷空 Store Buffer 并通过 MESI 广播失效消息，比 `mfence` 指令更快）。
- **ARM64（弱有序）**：没有 TSO 保证，HotSpot 会分别生成 `ldar`（Load-Acquire）和 `stlr`（Store-Release）等显式内存序指令。

> [!NOTE]
> **面试纠偏**：千万不要说“`volatile` 禁用了 CPU 缓存”——CPU 照样用 L1/L2/L3 缓存，只是通过 `lock` 前缀/内存屏障强制刷出 Store Buffer，并借助 MESI 缓存一致性协议让其他核缓存行失效，下次读取时重新从总线/共享缓存拉取最新值。

### 5.3 两大经典应用场景

**场景一：状态标志位（单次写入不依赖旧值）**

```java
private volatile boolean running = true;

public void runLoop() {
    while (running) {
        doWork();
    }
}

public void stop() {
    running = false; // 纯赋值，不依赖旧值
}
```

**场景二：双重检查锁（DCL）单例**

```java
public class Singleton {
    private static volatile Singleton instance; // 必须加 volatile

    private Singleton() {}

    public static Singleton getInstance() {
        if (instance == null) {                // 第一次检查：绝大多数调用无锁直接返回
            synchronized (Singleton.class) {
                if (instance == null) {        // 第二次检查：防止多线程同时通过第一次检查后重复创建
                    instance = new Singleton();
                }
            }
        }
        return instance;
    }
}
```

**为什么 `instance` 必须加 `volatile`？**
`instance = new Singleton()` 在底层分为三步：
1. 在堆上分配对象内存空间；
2. 执行构造器初始化对象字段；
3. 将 `instance` 引用指向刚分配的内存地址。

如果没有 `volatile`，步骤 2 和 3 没有单线程数据依赖，可能被重排为 **1 → 3 → 2**。此时线程 A 刚执行完 3（`instance != null`，但对象字段全是默认零值），线程 B 进入第一次检查发现 `instance != null`，直接把一个**半成品对象**返回给业务方使用，引发空指针或脏数据。加上 `volatile` 后，写前的 `StoreStore` 屏障禁止把步骤 2 重排到步骤 3 之后，彻底封死这个漏洞。

工程实践里，如果单例不需要运行时传参，直接用**静态内部类（利用类加载 `<clinit>` 天然线程安全）**或**枚举单例**比手写 DCL 更简洁可靠。

### 5.4 volatile 与 synchronized 对比

| 对比维度 | `volatile` | `synchronized` |
|---|---|---|
| 可见性 | 保证 | 保证 |
| 有序性 | 禁止重排序 | 保证（临界区串行等价） |
| 原子性 | **不保证**复合操作 | 保证整个临界区原子执行 |
| 线程阻塞 | 不会阻塞 | 竞争激烈时挂起阻塞 |
| 修饰范围 | 仅修饰变量（实例/静态字段） | 修饰方法或代码块 |
| 适用场景 | 状态开关、不可变快照发布、DCL 单例 | 复合读改写、多变量不变量保护 |

### 5.5 面试追问

- **问：什么时候可以用 `volatile` 替代锁？**
  - **答**：必须同时满足两个条件：① 对变量的写操作**不依赖当前值**（如直接赋布尔标志、发布不可变对象引用），或只有一个线程负责写；② 该变量不与其他状态变量共同参与不变量约束。凡是涉及“先读后改写”（`i++`、`if (a == 0) a = 1`），都不能只靠 `volatile`。
- **问：`volatile` 修饰数组或对象引用时，修改数组元素或对象属性可见吗？**
  - **答**：`volatile` 只修饰**引用本身**，修改 `arr[0] = 1` 不会触发 `volatile` 写屏障。要保证数组元素的可见性/原子性，应使用 `AtomicIntegerArray` / `AtomicReferenceArray` 或 `VarHandle`；要发布对象新状态，应构造新不可变对象并整体替换 `volatile` 引用。

---

## 6. synchronized 原理与锁升级

`synchronized` 是 Java 内置的互斥同步关键字，也是校招面试被问得最深、最细的知识点之一。这一章把**锁对象、字节码与 `ObjectMonitor` 队列、64 位 Mark Word 位布局、轻量级锁 Lock Record 交换过程、`identityHashCode` 对锁升级的影响、以及 JIT 锁优化**一次讲透。

### 6.1 三种写法与锁对象

```java
public class SyncTargetDemo {
    private final Object guard = new Object();

    // 1. 修饰实例方法：锁当前实例 this
    public synchronized void instanceMethod() {}

    // 2. 修饰静态方法：锁当前类的 Class 对象（SyncTargetDemo.class）
    public static synchronized void staticMethod() {}

    // 3. 修饰代码块：锁括号中指定的对象（粒度最细，生产首选）
    public void blockMethod() {
        synchronized (guard) {
            // 临界区
        }
    }
}
```

三条核心认知：
1. **锁的是对象，不是代码**：两个线程只有竞争**同一个对象实例**的监视器才会互斥。不同实例调用 `instanceMethod()` 互不阻塞；同一个类的 `instanceMethod()` 和 `staticMethod()` 也互不阻塞（分别锁 `this` 和 `Class`）。
2. **锁对象必须私有且 `final`**：严禁锁字符串常量（可能被常量池复用，导致毫不相干的业务互相阻塞）、基本类型包装类（如 `Integer` 的 `-128~127` 缓存池）或可变字段（引用被改掉后，新老线程锁的根本不是同一把锁）。
3. **天然可重入**：同一线程在持锁期间再次进入同一把锁，重入计数 `+1`，退出时 `-1`，减至 `0` 才真正释放。

### 6.2 64 位 Mark Word 位布局与锁状态

HotSpot 中每个 Java 对象在堆内存里都由三部分组成：**对象头（Mark Word + Klass Pointer，数组还含长度）+ 实例数据 + 对齐填充**。锁信息就保存在 **64 位 Mark Word** 中（以 JDK 8 64 位开启指针压缩为例）：

| 锁状态 | 高 56 bit ~ 低 8 bit 位布局（共 64 bit） | 偏向标志（1 bit） | 锁标志位（2 bit） |
|---|---|---|---|
| **无锁（Normal）** | `unused(25)` \| `identity_hashCode(31)` \| `unused(1)` \| `分代年龄(4)` | `0` | `01` |
| **偏向锁（Biased）** | `偏向线程 ID(54)` \| `Epoch(2)` \| `unused(1)` \| `分代年龄(4)` | `1` | `01` |
| **轻量级锁（Lightweight）** | `指向当前线程栈帧中 Lock Record 的指针(62)` | — | `00` |
| **重量级锁（Heavyweight）** | `指向堆/C++ 堆中 ObjectMonitor 的指针(62)` | — | `10` |
| **GC 标记（Marked）** | `空（GC 阶段用于记录转发/标记信息）(62)` | — | `11` |

仔细看这张表，立刻就能推出几个经典面试题的答案：
- **为什么对象分代年龄最大只有 15？** 因为 Mark Word 里只给分代年龄留了 `4 bit`（`0~15`）。
- **为什么 `System.identityHashCode()` 会禁用偏向锁或触发膨胀？** 看第一行和第二行：无锁状态下 `identity_hashCode` 占了 `31 bit`，而偏向锁把这 `31 bit` 挪去存了 `54 bit` 的线程 ID 和 `2 bit` 的 Epoch，**根本没地方放 hashCode**！因此：
  1. 如果一个对象在**进入偏向锁之前**已经调用过 `identityHashCode()`（或未重写的 `Object.hashCode()`），它的 Mark Word 已经存了不可丢弃的 hashCode，JVM 会直接跳过偏向锁，进入**轻量级锁**（把含 hashCode 的 Mark Word 暂存到栈帧的 Displaced Mark Word 里）。
  2. 如果一个对象**正处于偏向锁状态**时被调用了 `identityHashCode()`，JVM 必须立刻撤销偏向锁并**直接膨胀为重量级锁**，把 hashCode 存到 `ObjectMonitor` 的 `_header` 字段中。

> [!NOTE]
> **版本边界**：偏向锁是早期 HotSpot（JDK 6~14）针对单线程反复加锁的优化。由于现代多核高并发应用中，偏向锁撤销需要进入 **STW 安全点（Safepoint）** 暂停所有线程，收益往往抵不上撤销成本，**[JEP 374](https://openjdk.org/jeps/374) 从 JDK 15 起默认禁用偏向锁**（后续版本逐步移除代码）。面试回答锁升级时，既要讲清经典四态，也要主动点出 JDK 15+ 默认跳过偏向锁。

### 6.3 轻量级锁：Lock Record 与 Displaced Mark Word

没有激烈竞争（或多线程交替执行）时，HotSpot 使用**轻量级锁**避免走操作系统互斥量（Mutex）挂起线程。它的加锁与解锁过程完全在用户态通过栈帧 + CAS 完成：

**加锁过程**：
1. 线程进入 `synchronized` 块时，JVM 在**当前线程的栈帧**中开辟一块空间，称为 **Lock Record（锁记录）**，包含两个字段：`Displaced Mark Word`（用来备份对象原来的 Mark Word）和 `owner`（指向锁对象）。
2. JVM 先把锁对象当前的 Mark Word（无锁态 `01`）拷贝到栈帧的 `Displaced Mark Word` 中。
3. 接着使用 **CAS** 尝试将锁对象的 Mark Word 更新为**指向该 Lock Record 的指针**，并将最低两位改为 `00`。
4. **如果 CAS 成功**：当前线程获得轻量级锁。
5. **如果重入**：同一线程再次进入该锁时，仍会在栈帧新建一条 Lock Record，但它的 **`Displaced Mark Word` 设为 `null`**（作为重入计数标记，退出时每遇到一条 `null` 记录就弹出，不改对象头）。
6. **如果 CAS 失败**：说明有其他线程正在持有这把锁（或已膨胀）。此时先短暂自适应自旋（尝试等对方很快释放），若仍失败，则将锁**膨胀（Inflate）为重量级锁**，把对象头 Mark Word 改为指向 `ObjectMonitor` 的指针（最低两位 `10`），当前线程阻塞等待。

**解锁过程**：
1. 遍历栈帧中指向该对象的 Lock Record：若 `Displaced Mark Word == null`，说明是一次重入退出，直接清除该记录即可。
2. 退到最外层时，使用 **CAS** 将 `Displaced Mark Word` 还原回对象的 Mark Word（恢复 `01` 无锁态）。
3. **如果 CAS 失败**：说明持锁期间发生了竞争，其他线程已经把这把锁膨胀成了重量级锁（Mark Word 已被改成 `10` 指针）。此时释放方转入重量级锁解锁路径：释放 `ObjectMonitor` 并唤醒 `_EntryList` / `_cxq` 中挂起的等待线程。

<!--demo:锁升级可视化.html-->

### 6.4 重量级锁：字节码与 ObjectMonitor 内部队列

从字节码层面看：
- **同步代码块**：编译为 `monitorenter` 和 `monitorexit` 指令。注意一个 `synchronized` 块通常会生成**两条 `monitorexit`**——一条在正常退出路径，一条在编译器自动生成的异常处理器（`exception table`）里，确保抛异常时也能自动释放锁。
- **同步方法**：不生成 `monitorenter/exit`，而是在方法访问标志上打上 `ACC_SYNCHRONIZED`，由方法调用和返回指令隐式完成加解锁。

重量级锁底层对应 HotSpot 的 C++ 类 **`ObjectMonitor`**，核心字段有五个：
- `_owner`：指向当前持有锁的线程；
- `_recursions`：当前线程的重入次数；
- `_cxq`（Contention List）：竞争队列，所有新来抢锁失败的线程先通过 CAS 压入这个无锁栈顶（LIFO）；
- `_EntryList`：候选者队列，当 `_owner` 释放锁时，会按策略把 `_cxq` 中的线程搬到 `_EntryList`，唤醒队首（OnDeck 线程）重新竞争锁（非公平：新到的线程仍可能直接 CAS 抢走锁）；
- `_WaitSet`：调用 `obj.wait()` 后释放锁并进入等待的线程集合。

```mermaid
flowchart LR
    T["新来抢锁线程"] -->|"CAS 抢 _owner 成功"| OWNER["_owner (持有锁)\n_recursions >= 1"]
    T -->|"抢锁失败"| CXQ["_cxq (竞争栈)"]
    CXQ -->|"释放时迁移"| ENTRY["_EntryList (候选队列)"]
    ENTRY -->|"被唤醒竞争 _owner"| OWNER
    OWNER -->|"调用 obj.wait()\n释放全部重入层数"| WAIT["_WaitSet (WAITING)"]
    WAIT -->|"obj.notify() / notifyAll()\n移回竞争队列"| ENTRY
```

**为什么 `wait()` / `notify()` 必须在 `synchronized` 内，且判断条件必须用 `while`？**

```java
synchronized (lock) {
    while (!condition) {  // 必须用 while，绝不能用 if！
        lock.wait();      // 1. 释放 lock 的全部重入层数  2. 当前线程进入 _WaitSet (WAITING)
    }
    consume();
    lock.notifyAll();     // 把 _WaitSet 中的线程移到 _EntryList，注意此时并不立即释放锁！
} // 退出同步块时才真正释放 _owner，被唤醒线程从 WAITING 转为 BLOCKED 重新抢锁
```

1. **必须在锁内**：防止**丢失唤醒（Lost Wakeup）**。若不持锁，消费者刚判断 `condition == false` 准备调 `wait()` 时被切走，生产者把条件改真并 `notify()`，这次通知就彻底打空，消费者随后进入永久休眠。锁把“检查条件 + 进入 `_WaitSet`”与“修改条件 + `notify`”互斥隔开。
2. **必须用 `while`**：两个原因——① 操作系统底层可能发生**虚假唤醒（Spurious Wakeup）**；② 即便是正常 `notifyAll()` 唤醒，从醒来到重新抢回 `_owner` 这段空档里，条件可能已经被别的线程抢先消费掉了。用 `while` 重查谓词才能保证继续执行时前提必然成立。
3. **`notify()` vs `notifyAll()`**：单条件且任意被唤醒者都能推进时 `notify()` 才安全；如果生产者和消费者共用同一个监视器等待集，`notify()` 可能正好叫醒同类，导致双方全部睡死（信号丢失死锁）。保守写法一律用 `notifyAll()`，或换 `ReentrantLock` 拆分多个 `Condition`。

<!--lab:jc-monitor-->

### 6.5 JIT 编译器锁优化：锁消除与锁粗化

除了对象头锁升级，HotSpot 的 C2 JIT 编译器还会结合**逃逸分析（Escape Analysis）**在运行期自动消除或合并多余的锁：

**1. 锁消除（Lock Elimination）**  
如果逃逸分析证明某个锁对象只在当前线程栈内创建和使用、绝不会逃逸到其他线程，JIT 会直接删掉该对象上的加解锁指令：

```java
public String concat(String a, String b) {
    // StringBuffer.append 是 synchronized 方法，但 sb 是局部变量，不会逃逸出方法
    // C2 JIT 经逃逸分析后会直接消除 append 上的锁开销
    StringBuffer sb = new StringBuffer();
    sb.append(a);
    sb.append(b);
    return sb.toString();
}
```

**2. 锁粗化（Lock Coarsening）**  
如果代码在循环内或连续语句中反复对**同一个对象**加锁解锁，频繁进出监视器反而更慢，JIT 会把锁范围扩大合并成一次：

```java
// 优化前：循环 100 次反复加锁、解锁同一个 lock
for (int i = 0; i < 100; i++) {
    synchronized (lock) {
        buf.append(i);
    }
}

// JIT 锁粗化等价效果：合并为一次加解锁（注意：锁内不能有长时间阻塞或外部调用）
synchronized (lock) {
    for (int i = 0; i < 100; i++) {
        buf.append(i);
    }
}
```

### 6.6 面试追问

- **问：对象调用 `hashCode()` 后还能用偏向锁吗？**
  - **答**：不能。64 位 Mark Word 中，偏向锁把原本存放 `31 bit identity_hashCode` 的位置用来存放 `54 bit` 线程 ID 和 `2 bit` Epoch 了。如果对象已经计算过 `identityHashCode`，就无法进入偏向锁，直接走轻量级锁（把原 Mark Word 备份到栈帧 Displaced Mark Word）；如果正在偏向锁状态下调用 `identityHashCode`，则会撤销偏向锁并直接膨胀为重量级锁，把 hashCode 存入 `ObjectMonitor`。
- **问：为什么不要在 `synchronized` 里做远程调用或慢 IO？**
  - **答**：一方面，持锁期间其他竞争同一对象的线程全部阻塞在 `BLOCKED` 状态，假设一次 RPC 耗时 50ms，这把锁的全局吞吐上限立刻被锁死在 20 QPS；另一方面，在 JDK 21~23 中，虚拟线程在 `synchronized` 内部阻塞还会触发 Pinning 钉住载体线程（详见第 16 章）。正确做法是在锁内只拷贝必要快照或修改内存状态，把 IO 放到锁外执行。

---

## 7. CAS 与原子类

锁属于**悲观同步**（默认冲突一定会发生，先互斥再干活）；**CAS（Compare And Swap，比较并交换）**则是**乐观无锁同步**的基石：不挂起线程，直接尝试原子更新，冲突了就重读最新值再试。

### 7.1 CAS 原理与自旋循环

CAS 包含三个操作数：**内存位置 V、预期旧值 A、目标新值 B**。当且仅当内存位置 V 的当前值等于 A 时，才原子地将其更新为 B，并返回是否成功（或返回旧值）。整个比较和交换由一条 CPU 硬件原子指令完成——在 x86 上对应 **`lock cmpxchg`**，通过锁定缓存行（Cache Lock）或总线保证多核原子性，同时天然带有全内存屏障语义。

在 Java 中，CAS 通过 `Unsafe`（内部 API）或 JDK 9+ 的 `VarHandle` 暴露，封装为 `java.util.concurrent.atomic` 原子类。以 `AtomicInteger.getAndAddInt` 为例，底层就是典型的 **CAS + 自旋（Spin Loop）**：

```java
// AtomicInteger 内部调用 Unsafe.getAndAddInt 的等价逻辑
public final int getAndAddInt(Object o, long offset, int delta) {
    int v;
    do {
        v = getIntVolatile(o, offset);          // 1. volatile 读当前最新值
    } while (!weakCompareAndSetInt(o, offset, v, v + delta)); // 2. CAS 尝试更新，失败则重读重试
    return v;
}
```

**一个经典误区**：用了 `AtomicInteger` 不等于任意组合操作都原子！比如：
```java
// 错误：先 get 再 decrementAndGet，依然是“检查-修改”两步，并发下会超卖到 -1！
if (stock.get() > 0) {
    stock.decrementAndGet();
}

// 正确：把“判断前提 + 扣减”放进同一个 CAS 自旋循环
boolean reserve() {
    for (;;) {
        int cur = stock.get();
        if (cur <= 0) return false;
        if (stock.compareAndSet(cur, cur - 1)) return true;
    }
}
```

注意传给 `updateAndGet` / `accumulateAndGet` 的 Lambda 函数在 CAS 冲突时会被**重复执行多次**，因此 Lambda 必须是无副作用的纯计算，切忌在里面写日志、扣外部余额或发消息。

<!--lab:jc-cas-->

### 7.2 CAS 的三大局限与 ABA 栈反例

CAS 并非银弹，有三个经典缺点：
1. **高竞争下自旋烧 CPU**：几十个线程同时抢改同一个热点变量，大量线程不断 CAS 失败重试，导致 CPU 飙高和严重的缓存行乒乓（Cache Line Bouncing）。
2. **只能保证单个共享变量的原子操作**：要同时原子修改两个变量，要么把它们打包成一个不可变对象交给 `AtomicReference` 整体替换，要么上锁。
3. **ABA 问题**：线程 1 读到值是 A，准备改成 C；期间线程 2 把它改成 B 又改回 A；线程 1 醒来执行 CAS 时看到还是 A，误以为“什么都没变”就提交成功了。

**如果是简单计数器，ABA 可能无所谓；但在无锁链表/无锁栈里，ABA 会直接破坏数据结构！**

来看经典的**无锁栈（Treiber Stack）ABA 翻车反例**：假设栈中初始节点为 `top -> A -> B -> C`，且程序为了减少 GC 复用了弹出的旧节点。

| 步序 | 慢线程 T1（准备 pop） | 快线程 T2 | 栈的真实链表状态 |
|---|---|---|---|
| 1 | 读到 `head = A`，记住 `next = B`，准备执行 `CAS(top, A, B)` 时被切走 | — | `top → A → B → C` |
| 2 | 暂停中 | `pop()` 弹出 `A` | `top → B → C` |
| 3 | 暂停中 | `pop()` 弹出 `B`（交给业务复用） | `top → C` |
| 4 | 暂停中 | 把复用节点 `A` 重新 `push(A)` 入栈（此时 `A.next = C`） | `top → A → C` |
| 5 | 恢复执行：`CAS(top, A, B)` 发现 `top == A`，**竟然成功了！** | — | **`top → B`**（`C` 凭空丢失，已被释放的 `B` 又挂回了栈顶！） |

**解决方案：版本号 / 戳记**  
使用 **`AtomicStampedReference<V>`**，每次修改引用时把 `int stamp` 版本号 `+1`（`A(1) → B(2) → A(3)`），CAS 同时比对**引用和版本号**；若只关心“有没有动过”可以用 `AtomicMarkableReference<V>`（附带一个 `boolean` 标记位）。

```java
import java.util.concurrent.atomic.AtomicStampedReference;

public class AbaFixDemo {
    public static void main(String[] args) {
        String a = "A", b = "B";
        AtomicStampedReference<String> ref = new AtomicStampedReference<>(a, 1);

        int[] stampHolder = new int[1];
        // 必须用 get(stampHolder) 一次性原子获取“引用 + 版本号”配对，避免分两次读跨过更新
        String expectedRef = ref.get(stampHolder);
        int expectedStamp = stampHolder[0];

        // 模拟快线程完成 A(1) -> B(2) -> A(3)
        ref.compareAndSet(a, b, 1, 2);
        ref.compareAndSet(b, a, 2, 3);

        // 慢线程拿着旧版本号 1 尝试更新，直接被拦下
        boolean ok = ref.compareAndSet(expectedRef, "C", expectedStamp, expectedStamp + 1);
        System.out.println("慢线程 CAS 结果 = " + ok + ", 当前值 = " + ref.getReference()
                + ", 当前版本 = " + ref.getStamp()); // false, A, 3
    }
}
```

<!--lab:jc-aba-->

### 7.3 高并发热点计数：LongAdder 与伪共享

在 32 核机器上统计 QPS，所有线程同时调 `AtomicLong.incrementAndGet()` 会全部打在同一个 `value` 变量上，CAS 失败率极高。JDK 8 引入的 **`LongAdder`**（继承自 `Striped64`）用**空间换时间、分散热点**彻底解决了这个问题：

- **低竞争时**：直接 CAS 更新单个 `volatile long base`，零额外开销；
- **出现竞争时**：懒初始化一个 `Cell[] cells` 槽位数组（2 的幂次扩容，上限通常不超过 CPU 核数），每个线程按自己的探针哈希值映射到不同 `Cell` 上各自独立 CAS 累加；
- **消除伪共享（False Sharing）**：CPU 缓存以 **缓存行（Cache Line，通常 64 字节）** 为最小同步单位。如果数组里相邻两个 `Cell` 的 `value` 落在同一条 64 字节缓存行里，Core 0 改 `cells[0]` 会把 Core 1 正在读写的 `cells[1]` 一并失效。HotSpot 在 `Striped64.Cell` 类上加了 **`@jdk.internal.vm.annotation.Contended`** 注解（前后自动填充字节），确保每个 `Cell` 独占一条缓存行。
- **代价与取舍**：调用 `sum()` 时只是遍历 `base` + 所有 `Cell.value` 求和，**不加全局锁**，因此高并发写入期间 `sum()` 返回的是**弱一致近似值**。
  - **监控/统计/QPS 计数** → 用 `LongAdder`（写吞吐比 `AtomicLong` 高数倍）；
  - **精确序列号/全局唯一 ID/严格扣减余额** → 用 `AtomicLong`（强一致原子读改写）。

### 7.4 面试追问

- **问：CAS 的底层实现和三大缺点是什么？**
  - **答**：Java 通过 `Unsafe`/`VarHandle` 调用 CPU 原子指令（x86 为 `lock cmpxchg`）实现。三大缺点：① 高竞争下自旋消耗大量 CPU；② 只能保证单个共享变量的原子性；③ 存在 ABA 问题（无锁栈/链表下会导致数据损坏），需用 `AtomicStampedReference` 加版本号解决。
- **问：`LongAdder` 为什么比 `AtomicLong` 快？能完全替代 `AtomicLong` 吗？**
  - **答**：`LongAdder` 通过 `base` + `Cell[]` 分段把写竞争分散到多个槽位，并用 `@Contended` 填充避免缓存行伪共享，大幅降低 CAS 冲突。但它不能完全替代 `AtomicLong`：第一，`sum()` 无锁求和只保证最终一致，不保证强一致快照；第二，它只支持累加，不支持 `compareAndSet` 条件扣减或严格递增 ID 生成。

---

## 8. AQS 源码精读

**AQS（`AbstractQueuedSynchronizer`）**是整个 `java.util.concurrent` 同步器家族的发动机：`ReentrantLock`、`ReentrantReadWriteLock`、`Semaphore`、`CountDownLatch`、`ThreadPoolExecutor.Worker` 全部建立在它之上。

> **源码版本说明**：面试中 90% 的 AQS 源码追问基于 **JDK 8 / 11 经典实现**（`addWaiter`、`acquireQueued`、`shouldParkAfterFailedAcquire`、`waitStatus = 1/-1/-2/-3`）。本章按经典 JDK 8/11 源码逐行精读，并在末尾补充 **JDK 17+/21/25 的内部重构差异**，确保无论面试官问哪个版本都能对答如流。

### 8.1 AQS 核心设计：一个 state + 一条 CLH 双向队列 + 模板方法

AQS 用**模板方法模式**把并发控制拆成两层：
- **AQS 基类负责通用脏活**：线程抢锁失败后的入队排队、阻塞挂起（`LockSupport.park`）、超时、响应中断、释放后的唤醒传播；
- **子类只负责定义“资源怎么算拿到”**：重写 5 个受保护的钩子方法，操作同一个 `private volatile int state`：
  - 独占模式：`tryAcquire(int)`、`tryRelease(int)`、`isHeldExclusively()`
  - 共享模式：`tryAcquireShared(int)`（返回 `<0` 失败、`0` 成功但无余量、`>0` 成功且后继可能也能拿）、`tryReleaseShared(int)`

**核心数据结构**：
1. **`private volatile int state`**：同步状态。在 `ReentrantLock` 里表示重入次数；在 `Semaphore` 里表示剩余许可数；在 `CountDownLatch` 里表示倒计数值；在 `ReentrantReadWriteLock` 里高 16 位存读锁计数、低 16 位存写锁重入计数。
2. **CLH 变体双向同步队列**：由 `head` 和 `tail` 指向的 `Node` 双向链表。**`head` 永远是一个哨兵节点（哑节点 / 当前已拿到锁的节点）**，真正排队等待的线程从 `head.next` 开始。

```mermaid
flowchart LR
    H["head (哨兵 / 当前持锁者)\nwaitStatus = -1 (SIGNAL)"] <-->|"prev / next"| N1["Node 1 (线程 B)\nwaitStatus = -1 (SIGNAL)"]
    N1 <-->|"prev / next"| N2["Node 2 (线程 C)\nwaitStatus = 0"]
    T["tail"] --> N2
```

3. **`Node.waitStatus` 五种状态值（必背）**：

| 值 | 常量名 | 含义 |
|---|---|---|
| `0` | 初始值 | 新节点入队时的默认状态 |
| `1` | `CANCELLED` | 节点因超时或中断被取消，**终态**，不会再参与竞争，等待被踢出队列 |
| `-1` | `SIGNAL` | **表示“我的后继节点需要被唤醒”**——当前节点释放锁或取消时，必须 `unpark` 后继节点 |
| `-2` | `CONDITION` | 节点当前在 `ConditionObject` 的单向条件队列中等待，直到被 `signal()` 转移到同步队列 |
| `-3` | `PROPAGATE` | 共享模式下，指示下一次 `acquireShared` 需要无条件向后传播唤醒状态（防止共享唤醒丢失） |

> 记忆窍门：**大于 0 是取消（`1`），小于 0 都是有效等待态（`-1` 通知后继、`-2` 条件队列、`-3` 共享传播）**。

### 8.2 独占模式获取：`acquire` → `addWaiter` → `acquireQueued`

来看独占加锁的总入口 `acquire(int arg)`：

```java
public final void acquire(int arg) {
    if (!tryAcquire(arg) &&
        acquireQueued(addWaiter(Node.EXCLUSIVE), arg))
        selfInterrupt(); // 排队期间如果被中断过，拿到锁后再把中断标志补上
}
```

简短三行，环环相扣：
1. 先调子类实现的 `tryAcquire(arg)` 快速尝试抢锁，成功直接返回；
2. 失败则调 `addWaiter(Node.EXCLUSIVE)` 把当前线程包装成独占 `Node` 插入队列尾部；
3. 进入 `acquireQueued(node, arg)` 自旋/挂起，直到成为 `head.next` 且成功 `tryAcquire`；
4. 如果等待期间收到中断，`acquireQueued` 会先记下标志继续等锁，等拿到锁后由 `selfInterrupt()` 补发一次 `Thread.currentThread().interrupt()`。

#### 第一步：`addWaiter` 与 `enq`（为什么尾插是非原子的？）

```java
private Node addWaiter(Node mode) {
    Node node = new Node(Thread.currentThread(), mode);
    Node pred = tail;
    if (pred != null) {                     // 快速路径：队列已初始化
        node.prev = pred;                   // ① 先连新节点的 prev
        if (compareAndSetTail(pred, node)) {// ② CAS 把 tail 指向新节点（线性化点）
            pred.next = node;               // ③ 最后才回填旧尾节点的 next！
            return node;
        }
    }
    enq(node); // 队列为空，或上面 CAS 竞争失败，走自旋兜底
    return node;
}

private Node enq(final Node node) {
    for (;;) {
        Node t = tail;
        if (t == null) { // 懒初始化：先 CAS 创建一个空的哨兵节点同时作为 head 和 tail
            if (compareAndSetHead(new Node()))
                tail = head;
        } else {
            node.prev = t;
            if (compareAndSetTail(t, node)) {
                t.next = node;
                return t;
            }
        }
    }
}
```

**盯紧 ① ② ③ 三行——这是 AQS 面试最经典的灵魂追问！**
在步骤 ② `compareAndSetTail(pred, node)` 成功之后、步骤 ③ `pred.next = node` 执行之前，存在一个极短但真实的时间窗：
- **从 `tail` 往 `prev` 走**：指针已经完全连好（`node.prev == pred`），**100% 稳定可靠**；
- **从 `head` 往 `next` 走**：`pred.next` 此刻**还是 `null`**！

这直接决定了后面 `unparkSuccessor` **必须从 `tail` 往前扫描**，而不是从 `head` 往后找！

#### 第二步：`acquireQueued` 与 `shouldParkAfterFailedAcquire`

```java
final boolean acquireQueued(final Node node, int arg) {
    boolean failed = true;
    try {
        boolean interrupted = false;
        for (;;) {
            final Node p = node.predecessor();
            // 只有前驱是 head（说明自己排在有效队列第一位）才有资格去 tryAcquire！
            if (p == head && tryAcquire(arg)) {
                setHead(node);       // 拿到锁：自己晋升为新的哨兵 head（清空 thread 和 prev）
                p.next = null;       // 断开旧 head 的引用，帮助 GC
                failed = false;
                return interrupted;
            }
            // 没抢到（或前面还有人）：检查是否应该安全挂起
            if (shouldParkAfterFailedAcquire(p, node) &&
                parkAndCheckInterrupt()) // 底层 LockSupport.park(this)，醒来返回并清除中断标志
                interrupted = true;
        }
    } finally {
        if (failed)
            cancelAcquire(node); // 异常退出（如 tryAcquire 抛错）时将节点标记为 CANCELLED 并清理
    }
}
```

为什么要由 `shouldParkAfterFailedAcquire` 把前驱改成 `SIGNAL(-1)` 后再睡？看源码：

```java
private static boolean shouldParkAfterFailedAcquire(Node pred, Node node) {
    int ws = pred.waitStatus;
    if (ws == Node.SIGNAL)
        return true; // 前驱已承诺“释放时会叫醒我”，可以安心去 park 了
    if (ws > 0) {
        // 前驱是 CANCELLED(1)：一直往前跳过所有已取消节点，把自己挂到有效前驱后面
        do {
            node.prev = pred = pred.prev;
        } while (pred.waitStatus > 0);
        pred.next = node;
    } else {
        // 前驱是 0 或 PROPAGATE(-3)：CAS 把前驱设为 SIGNAL(-1)
        // 注意这里返回 false！让外层循环再试一次 tryAcquire，
        // 防止刚设完 SIGNAL 前驱恰好释放锁导致错过唤醒
        compareAndSetWaitStatus(pred, ws, Node.SIGNAL);
    }
    return false;
}
```

这个设计非常精妙：节点入队后**至少会给前驱打上 `SIGNAL` 标记，然后再回到外层循环重新检查一次 `tryAcquire`**，彻底封死了“我刚决定去睡，持锁者恰好释放完锁没看到我”的丢唤醒窗口。

<!--lab:jc-aqs-->

### 8.3 独占模式释放：`release` 与 `unparkSuccessor`（为什么从 tail 往前扫？）

```java
public final boolean release(int arg) {
    if (tryRelease(arg)) { // 只有完全释放（如重入计数归 0）才返回 true
        Node h = head;
        // h.waitStatus != 0 说明后继节点已经把 h 设成了 SIGNAL(-1)，需要去唤醒后继
        if (h != null && h.waitStatus != 0)
            unparkSuccessor(h);
        return true;
    }
    return false;
}

private void unparkSuccessor(Node node) {
    int ws = node.waitStatus;
    if (ws < 0)
        compareAndSetWaitStatus(node, ws, 0); // 清除当前节点的 SIGNAL 状态

    Node s = node.next;
    // 如果后继为 null（可能刚尾插完还没来得及设 next！）或后继已被取消（waitStatus > 0）
    if (s == null || s.waitStatus > 0) {
        s = null;
        // 关键：从 tail 沿着 prev 指针一路反向扫描，找到离 node 最近的一个有效节点！
        for (Node t = tail; t != null && t != node; t = t.prev)
            if (t.waitStatus <= 0)
                s = t; // 不 break！一直扫到 node 之前，最终留下的就是最靠前的有效节点
    }
    if (s != null)
        LockSupport.unpark(s.thread); // 唤醒该后继线程
}
```

这里把两个面试高频坑一次说透：
1. **为什么 `s == null || s.waitStatus > 0` 时必须从 `tail` 往前扫？**  
   正如 `enq()` 中看到的，新节点入队是先 `node.prev = t` → 再 `CAS(tail, t, node)` → 最后 `t.next = node`。因此任意时刻 `prev` 链都是完整不断裂的，而 `next` 指针可能短暂为 `null`（此外 `cancelAcquire` 时也可能断开 `next`）。从 `tail` 沿 `prev` 倒扫绝不会漏掉刚入队的新节点。
2. **倒扫循环里为什么不 `break`？**  
   队列顺序是 `head -> B(已取消) -> C(有效) -> D(有效) <- tail`。从 `tail` 往前扫，先遇到 `D` 暂存 `s = D`，继续往前遇到 `C` 覆盖为 `s = C`，跳过 `B`，走到 `head` 结束——最终唤醒的是**离 `head` 最近的 `C`**，而不是队尾的 `D`！

### 8.4 共享模式：`doAcquireShared` 与 `doReleaseShared`

`Semaphore`、`CountDownLatch` 和读写锁的读锁走共享模式。共享模式与独占模式最大的区别在于**唤醒传播（Propagation）**：一旦一个共享节点拿到资源且还有余量（`tryAcquireShared >= 0`），它必须在晋升为新 `head` 后继续把后面的共享节点一并叫醒（多米诺骨牌效应）。

```java
private void doAcquireShared(int arg) {
    final Node node = addWaiter(Node.SHARED); // 以 SHARED 模式入队
    boolean failed = true;
    try {
        boolean interrupted = false;
        for (;;) {
            final Node p = node.predecessor();
            if (p == head) {
                int r = tryAcquireShared(arg); // <0 失败；0 成功无余量；>0 成功且有余量
                if (r >= 0) {
                    setHeadAndPropagate(node, r); // 设为新 head，并在必要时继续向后唤醒！
                    p.next = null;
                    if (interrupted) selfInterrupt();
                    failed = false;
                    return;
                }
            }
            if (shouldParkAfterFailedAcquire(p, node) && parkAndCheckInterrupt())
                interrupted = true;
        }
    } finally {
        if (failed) cancelAcquire(node);
    }
}

private void setHeadAndPropagate(Node node, int propagate) {
    Node h = head;
    setHead(node);
    // 如果还有剩余资源(propagate > 0)，或旧/新 head 的 waitStatus < 0（包含 PROPAGATE(-3)）
    if (propagate > 0 || h == null || h.waitStatus < 0 ||
        (h = head) == null || h.waitStatus < 0) {
        Node s = node.next;
        if (s == null || s.isShared()) // 只要后继是共享节点，就触发传播唤醒
            doReleaseShared();
    }
}
```

**为什么要专门设计 `PROPAGATE = -3`？**  
假设 `Semaphore(2)` 被耗尽，T1、T2 依次在队列中挂起；此时 T3、T4 同时调用 `release()`。T3 把 `head.waitStatus` 从 `SIGNAL(-1)` 改成 `0` 并唤醒了 T1；在 T1 还没来得及 `setHead` 之前，T4 紧接着释放，看到 `head.waitStatus == 0` 认为没人可叫！如果此时不把 `head.waitStatus` 改成 `PROPAGATE(-3)` 留下记号，T1 醒来后即使拿到 `r == 0`（T3 刚给的 1 个许可被自己拿光了），也不知道 T4 刚刚又放了 1 个许可，T2 就会永久睡死。`doReleaseShared()` 在看到 `ws == 0` 时会 CAS 把它置为 `PROPAGATE(-3)`，让 `setHeadAndPropagate` 通过 `h.waitStatus < 0` 识别到这个记号，继续唤醒 T2。

### 8.5 ConditionObject：`await` 与 `signal` 队列流转

每个 `ReentrantLock.newCondition()` 都会创建一个 **`AQS.ConditionObject`**，内部维护一条独立的**单向条件队列**（`firstWaiter` → `nextWaiter` → `lastWaiter`），所有节点初始 `waitStatus = CONDITION(-2)`。

```mermaid
flowchart LR
    subgraph 条件队列["ConditionObject 单向条件队列 (waitStatus = -2)"]
        C1["firstWaiter (线程 A)"] -->|"nextWaiter"| C2["lastWaiter (线程 B)"]
    end
    subgraph 同步队列["AQS 双向同步队列"]
        H["head"] <--> S1["..."] <--> ST["tail"]
    end
    C1 -->|"signal() -> transferForSignal()\nCAS(-2 -> 0) + enq() 入队尾"| ST
```

**`await()` 的核心五步**：
1. `addConditionWaiter()`：把当前线程包装成 `Node(CONDITION)` 挂到条件队列尾部；
2. `fullyRelease(node)`：一次性释放当前线程持有的**全部重入层数**（并记录 `savedState`，因为重获锁后要原样恢复重入深度）；
3. `while (!isOnSyncQueue(node)) { LockSupport.park(this); ... }`：只要还没被 `signal()` 转移到同步队列，就挂起等待；
4. `acquireQueued(node, savedState)`：被转移到同步队列后，重新参与同步队列抢锁，拿回完整的 `savedState`；
5. `checkInterruptWhileWaiting`：处理等待期间发生的中断（中断发生在 `signal` 之前则抛出 `InterruptedException`；发生在 `signal` 之后则仅恢复中断标志 `selfInterrupt()`）。

**`signal()` 的核心步骤**：
1. 校验 `isHeldExclusively()`（未持锁直接抛 `IllegalMonitorStateException`）；
2. 从条件队列头部摘下 `firstWaiter`，调用 `transferForSignal(first)`：
   - 先 CAS 把节点状态从 `CONDITION(-2)` 改为 `0`（若失败说明该节点已超时或被中断取消，跳过找下一个）；
   - 调用 `enq(node)` 把节点追加到 **AQS 同步队列尾部**；
   - 把同步队列中它的前驱 `p` 的 `waitStatus` 设为 `SIGNAL(-1)`（若前驱已取消或 CAS 失败，则直接 `unpark` 让它自己去同步队列整理）。

注意：`signal()` **只负责把节点从条件队列搬到同步队列，并不会立刻释放锁**，被唤醒线程必须等调用 `signal()` 的线程 `unlock()` 后，才能在同步队列里重新抢到锁并从 `await()` 返回。

<!--lab:jc-condition-->

### 8.6 FairSync 与 NonfairSync 的唯一差别：`hasQueuedPredecessors()`

以 `ReentrantLock` 为例，公平锁和非公平锁在 `lock()` 和 `tryAcquire()` 上只有两处细微差别：
1. **入口**：`NonfairSync.lock()` 一上来就先 `compareAndSetState(0, 1)` 尝试直接插队抢锁；`FairSync.lock()` 老老实实直接调 `acquire(1)`。
2. **`tryAcquire(int acquires)`**：当 `state == 0` 时，`FairSync` 多了一个 **`!hasQueuedPredecessors()`** 判断——只要同步队列里有别的线程排在前面，就绝不插队！

```java
// 判断同步队列中是否已有比当前线程等得更久的前驱节点
public final boolean hasQueuedPredecessors() {
    Node t = tail;
    Node h = head;
    Node s;
    // 返回 true（有人排队，不能插队）的条件：
    // 1. h != t（队列已初始化且至少有一个真实等待节点）
    // 2. 且 (head.next == null [有线程正在 enq 尾插途中] 或 head.next 不是当前线程自己)
    return h != t &&
        ((s = h.next) == null || s.thread != Thread.currentThread());
}
```

### 8.7 补充：JDK 17+/21/25 的 AQS 源码演进

如果你在本地打开 JDK 21 或 JDK 25 的 `AbstractQueuedSynchronizer.java`，会发现代码比 JDK 8/11 精简了许多（这是 Doug Lea 在 JDK 14/15 进行的重写）：
- 节点不再把等待标记写在**前驱**的 `waitStatus = SIGNAL(-1)` 上，而是直接写在**自己**的 `status = WAITING(1)` 上；
- `CANCELLED` 改为负数（`int` 符号位 `0x80000000`），`COND = 2` 可与 `WAITING` 按位组合；
- `addWaiter` + `acquireQueued` + `doAcquireShared` 合并为一个统一的 `acquire(Node, int, boolean, boolean, boolean, long)` 大循环，唤醒方法也简化为 `signalNext(head)`。
- **对外语义与 CLH 双向队列、反向清理取消节点的核心思想完全一致**。面试时按 JDK 8/11 经典源码讲完后，顺嘴补一句 JDK 17+ 把 `SIGNAL` 改成了节点自身的 `WAITING` 标志，会非常加分。

### 8.8 面试追问

- **问：AQS 为什么用双向链表而不是单向链表？**
  - **答**：三个核心原因：① 节点因超时或中断取消时，需要通过 `prev` 快速找到有效前驱并把自身摘除；② 节点入队判断自己能否尝试抢锁时，需要检查 `node.predecessor() == head`；③ 尾插 `CAS(tail)` 与回填 `pred.next` 之间存在非原子窗口，释放唤醒时必须从 `tail` 沿 `prev` 反向遍历才能保证不漏节点。
- **问：AQS 的 `unparkSuccessor` 为什么不从 `head` 往后找，而要从 `tail` 往前找？**
  - **答**：因为 `addWaiter`/`enq` 入队分三步：先 `node.prev = t`，再 `CAS(tail, t, node)`，最后才 `t.next = node`。在第二步完成、第三步未执行时，`t.next` 仍是 `null`，从前往后会断链漏人；而从 `tail` 沿 `prev` 指针往前走始终完整，且不 `break` 一直扫到 `head` 之前就能精准定位离 `head` 最近的有效节点。

---

## 9. ReentrantLock 与锁家族

理解了 AQS，再看 `java.util.concurrent.locks` 里的三把常用显式锁——`ReentrantLock`、`ReentrantReadWriteLock`、`StampedLock`——一切设计都水到渠成。

### 9.1 ReentrantLock vs synchronized

| 对比维度 | `synchronized` | `ReentrantLock` |
|---|---|---|
| 实现层面 | JVM 关键字（字节码 + C++ ObjectMonitor） | JDK 类库（基于 AQS 纯 Java 实现） |
| 锁释放 | 退出同步块或抛异常时**自动释放** | 必须在 `try-finally` 中**手动 `unlock()`** |
| 响应中断 | 抢锁期间**不可中断** | `lockInterruptibly()` 支持中断放弃等锁 |
| 超时获取 | 不支持 | `tryLock(timeout, unit)` 支持超时失败，防死锁 |
| 公平性 | 仅非公平 | 构造器可选公平（`new ReentrantLock(true)`）或默认非公平 |
| 条件队列 | 仅 1 个 `_WaitSet` | 可 `newCondition()` 创建**多个精准条件队列** |

**标准写法（绝对不要把 `lock()` 放进 `try` 块里）**：
```java
lock.lock(); // 放 try 外面：如果加锁本身失败（如 lockInterruptibly 抛异常），不会在 finally 里误调 unlock 抛 IllegalMonitorStateException
try {
    // 临界区
} finally {
    lock.unlock(); // 保证任何异常路径都能释放锁
}
```

**为什么非公平锁吞吐量远高于公平锁？**  
释放锁时，队列里的队首线程正处于挂起状态，从内核态唤醒它需要一次上下文切换（微秒级）。非公平锁允许此刻恰好在 CPU 上运行的新线程直接“插队”拿锁，极可能在队首线程还没醒透之前就把活干完放锁了，极大减少了线程切换与 CPU 空转；代价是极端高并发下队列里的线程可能发生饥饿。

### 9.2 用双 Condition 实现可关闭的有界缓冲队列

`synchronized` 只有一个等待集，生产者和消费者挤在一起只能 `notifyAll()` 惊群；`ReentrantLock` 可以拆成 `notFull` 和 `notEmpty` 两个精准条件队列：

```java
import java.util.Objects;
import java.util.concurrent.locks.*;

public class BoundedBuffer<T> {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull  = lock.newCondition();
    private final Object[] items;
    private int head, tail, count;
    private boolean closed;

    public BoundedBuffer(int capacity) {
        this.items = new Object[capacity];
    }

    public void put(T value) throws InterruptedException {
        Objects.requireNonNull(value);
        lock.lockInterruptibly();
        try {
            while (!closed && count == items.length) {
                notFull.await(); // 队满：只在 notFull 队列等待
            }
            if (closed) throw new IllegalStateException("buffer closed");
            items[tail] = value;
            tail = (tail + 1) % items.length;
            count++;
            notEmpty.signal(); // 只精准唤醒一个消费者，不会吵醒其他生产者
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public T take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!closed && count == 0) {
                notEmpty.await(); // 队空：只在 notEmpty 队列等待
            }
            if (count == 0) return null; // 已关闭且排空
            T val = (T) items[head];
            items[head] = null;
            head = (head + 1) % items.length;
            count--;
            notFull.signal(); // 只精准唤醒一个生产者
            return val;
        } finally {
            lock.unlock();
        }
    }

    public void close() {
        lock.lock();
        try {
            closed = true;
            notFull.signalAll();  // 关闭时必须广播两个队列，让所有等待者退出
            notEmpty.signalAll();
        } finally {
            lock.unlock();
        }
    }
}
```

如果还要给 `take` 加总超时预算，记得在循环外记录 `long deadline = System.nanoTime() + timeoutNanos`，每次唤醒后重算剩余时间传给 `notEmpty.awaitNanos(remaining)`，千万不要在 `while` 里每次都重新等一个完整超时！

<!--lab:jc-ring-->

### 9.3 读写锁：ReentrantReadWriteLock

对于“读极多、写极少”的共享数据（如本地规则缓存、路由表），互斥锁会让所有并发读被迫串行。`ReentrantReadWriteLock` 实现**读读共享、读写互斥、写写互斥**。

**底层怎么用一个 32 位 `state` 同时表示读锁和写锁？**
- **高 16 位**（`state >>> 16`）：所有线程持有**读锁的总次数**（最多 65535），每个线程各自的重入次数另外记在 `ThreadLocal<HoldCounter>` 里；
- **低 16 位**（`state & 0xFFFF`）：当前写锁的**重入次数**（最多 65535）。

**锁降级（支持） vs 锁升级（不支持，会死锁！）**：
- **不支持锁升级（读锁 → 写锁）**：线程 A 和线程 B 同时持有读锁，如果都想不释放读锁直接申请写锁，A 等 B 放读锁，B 等 A 放读锁，直接永久死锁；哪怕只有单个线程自己也会被自己的读计数挡在外面。
- **支持锁降级（写锁 → 拿读锁 → 释放写锁）**：典型用于缓存刷新——改完数据后，在释放写锁前先拿到读锁，再放开写锁，可以保证自己随后读取缓存时**不会被另一个写线程插队改掉数据**：

```java
// 经典的缓存读写锁 + 锁降级写法
public Rule getRule() {
    rw.readLock().lock();
    try {
        if (valid) return cached;
    } finally {
        rw.readLock().unlock(); // 必须先释放读锁，绝不能直接升级写锁！
    }

    rw.writeLock().lock();
    try {
        if (!valid) {           // 双重检查：防其他线程刚重建完
            cached = loadFromDb();
            valid = true;
        }
        rw.readLock().lock();   // 锁降级：持写锁时先拿读锁
    } finally {
        rw.writeLock().unlock();// 释放写锁，仍保有读锁保护当前视图
    }

    try {
        return cached;          // 在读锁保护下安全使用一致视图
    } finally {
        rw.readLock().unlock();
    }
}
```

此外要注意**写锁饥饿**：在读请求源源不断的场景下，如果一直允许新读线程插队，排队的写线程可能迟迟拿不到锁。`ReentrantReadWriteLock` 非公平模式下内置了防写饥饿策略：如果同步队列的 `head.next` 是写线程，新来的读线程就会让步排队（`readerShouldBlock()`）。

<!--lab:jc-rw-->

### 9.4 乐观读锁：StampedLock

即便用了 `ReentrantReadWriteLock`，每次读锁依然要 CAS 修改共享 `state` 高 16 位，多核高频短读下仍存在缓存行竞争。JDK 8 引入的 **`StampedLock`** 新增了**乐观读（Optimistic Read）**：读取时不加任何锁、不写 `state`，只取一个版本戳 `stamp`，读完后调 `validate(stamp)` 检验期间有没有写锁介入。

```java
import java.util.concurrent.locks.StampedLock;

public class Point {
    private final StampedLock sl = new StampedLock();
    private double x, y;

    public void move(double deltaX, double deltaY) {
        long stamp = sl.writeLock();
        try {
            x += deltaX;
            y += deltaY;
        } finally {
            sl.unlockWrite(stamp);
        }
    }

    public double distanceFromOrigin() {
        long stamp = sl.tryOptimisticRead(); // 1. 无锁获取戳记（写锁被占时返回 0）
        double curX = x, curY = y;           // 2. 先拷贝到栈上局部变量！
        if (!sl.validate(stamp)) {           // 3. 校验期间是否发生过写操作
            stamp = sl.readLock();           // 4. 校验失败，退化为悲观读锁重读
            try {
                curX = x;
                curY = y;
            } finally {
                sl.unlockRead(stamp);
            }
        }
        return Math.hypot(curX, curY);       // 5. 只使用校验通过的局部快照计算
    }
}
```

**使用 `StampedLock` 的三个硬坑**：
1. **不可重入**：同一线程持有写锁后再调 `writeLock()` 会直接把自己锁死！
2. **不支持 `Condition`**：没有 `newCondition()` 方法。
3. **乐观读区域只能读基本类型或不可变引用快照**：不能在 `validate` 之前直接遍历可变集合或按读到的数组下标索引，否则中途被写线程修改，还没走到 `validate` 就先抛 `ArrayIndexOutOfBoundsException` 或 `NullPointerException` 了。

<!--lab:jc-stamp-->

### 9.5 面试追问

- **问：`ReentrantReadWriteLock` 为什么不支持读锁升级写锁，却支持写锁降级读锁？**
  - **答**：读锁是共享的，多个线程同时持读锁时如果直接升级写锁，彼此都会等待对方释放读锁，立刻造成死锁。写锁是独占的，当前进程里只有自己持有锁，在释放写锁前顺手获取读锁不会阻塞任何人；释放写锁后保留读锁，能防止其他写线程在自己读取刚写入的数据之前插队覆盖。
- **问：JDK 17+ 环境下，选 `synchronized` 还是 `ReentrantLock`？**
  - **答**：默认优先用 `synchronized`（语法简洁、异常自动释放、JIT 支持锁消除/粗化，性能在现代 JVM 上已与 `ReentrantLock` 非常接近）；只有需要**超时获取（`tryLock`）、可中断抢锁（`lockInterruptibly`）、公平锁、多 `Condition` 精准唤醒**，或在 JDK 21~23 虚拟线程中需要避免 `synchronized` 阻塞导致的 Pinning 时，才选用 `ReentrantLock`。

---

## 10. 并发集合

早期 JDK 的 `Hashtable` 和 `Collections.synchronizedMap` 对每个方法都加一把全局大锁，并发读也全部串行。JUC 提供的并发容器把锁粒度拆细甚至做到读完全无锁，是校招源码面试的绝对主力。

### 10.1 ConcurrentHashMap（JDK 8 源码精读）

先交代清楚版本演进，面试千万别说混：
- **JDK 7**：采用 **`Segment`（继承 `ReentrantLock`）分段锁**，默认 16 个 Segment，每个 Segment 管一小段 `HashEntry[]`，最大并发写度受限于 Segment 数量（初始化后不可扩容）。
- **JDK 8+**：彻底废弃 `Segment`，数据结构改为与 `HashMap` 相同的 **`Node[] table`（数组 + 链表 + 红黑树）**，并发控制升级为 **`CAS`（空桶插入）+ `synchronized`（只锁单个桶的头节点）+ 无锁读 + 多线程协助扩容**。锁粒度从 16 段直接细化到每个数组槽位。

#### 1. 哈希扰动与懒初始化：`spread` 与 `initTable`

```java
static final int HASH_BITS = 0x7fffffff; // 最高位清 0，保证普通节点 hash 一定为正数
// 负 hash 留给特殊节点：MOVED = -1 (ForwardingNode 扩容转发节点), TREEBIN = -2 (红黑树根), RESERVED = -3 (computeIfAbsent 占位)

static final int spread(int h) {
    // 高 16 位异或低 16 位减少哈希冲突，再 & HASH_BITS 保证结果非负
    return (h ^ (h >>> 16)) & HASH_BITS;
}
```

构造 `new ConcurrentHashMap<>()` 时**并不会立刻分配数组**，直到第一次 `put` 才调用 `initTable()` 懒加载。协调多线程初始化靠的是核心控制变量 **`private transient volatile int sizeCtl`**：
- `sizeCtl == -1`：有线程正在初始化数组；
- `sizeCtl == -(1 + 正在协助扩容的线程数)`（JDK 8 低 16 位）：正在扩容；
- `sizeCtl == 0`：未初始化，默认初始容量 16；
- `sizeCtl > 0`：未初始化时表示初始容量，初始化后表示下一次扩容的阈值（`0.75 * capacity`）。

```java
private final Node<K,V>[] initTable() {
    Node<K,V>[] tab; int sc;
    while ((tab = table) == null || tab.length == 0) {
        if ((sc = sizeCtl) < 0)
            Thread.yield(); // 其他线程正在初始化，礼让自旋等待
        else if (U.compareAndSwapInt(this, SIZECTL, sc, -1)) { // CAS 抢到初始化权
            try {
                if ((tab = table) == null || tab.length == 0) {
                    int n = (sc > 0) ? sc : DEFAULT_CAPACITY; // 默认 16
                    Node<K,V>[] nt = (Node<K,V>[]) new Node<?,?>[n];
                    table = tab = nt;
                    sc = n - (n >>> 2); // 阈值 = 0.75 * n
                }
            } finally {
                sizeCtl = sc; // 无论成败写回 sizeCtl
            }
            break;
        }
    }
    return tab;
}
```

#### 2. 核心写入流程：`putVal` 逐行拆解

```java
final V putVal(K key, V value, boolean onlyIfAbsent) {
    if (key == null || value == null) throw new NullPointerException(); // 严格禁止 null 键值
    int hash = spread(key.hashCode());
    int binCount = 0;
    for (Node<K,V>[] tab = table;;) {
        Node<K,V> f; int n, i, fh;
        if (tab == null || (n = tab.length) == 0)
            tab = initTable();                                  // ① 懒初始化数组
        else if ((f = tabAt(tab, i = (n - 1) & hash)) == null) {// ② volatile 读桶首为空
            // 空桶直接 CAS 写入新节点，无锁完成！失败则进入下一轮自旋
            if (casTabAt(tab, i, null, new Node<K,V>(hash, key, value, null)))
                break;
        }
        else if ((fh = f.hash) == MOVED)                        // ③ 撞见 ForwardingNode(-1)
            tab = helpTransfer(tab, f);                         // 当前线程先去协助扩容搬迁！
        else {                                                  // ④ 非空普通桶或树桶
            V oldVal = null;
            synchronized (f) {                                  // 只锁当前桶的头节点 f
                if (tabAt(tab, i) == f) {                       // 双重检查：防止等锁期间头节点被删或被迁移
                    if (fh >= 0) {                              // 普通链表
                        binCount = 1;
                        for (Node<K,V> e = f;; ++binCount) {
                            K ek;
                            if (e.hash == hash && ((ek = e.key) == key || (ek != null && key.equals(ek)))) {
                                oldVal = e.val;
                                if (!onlyIfAbsent) e.val = value;
                                break;
                            }
                            Node<K,V> pred = e;
                            if ((e = e.next) == null) {
                                pred.next = new Node<K,V>(hash, key, value, null); // 尾插法
                                break;
                            }
                        }
                    } else if (f instanceof TreeBin) {          // 红黑树代理节点 TreeBin
                        binCount = 2;
                        Node<K,V> p = ((TreeBin<K,V>)f).putTreeVal(hash, key, value);
                        if (p != null) {
                            oldVal = p.val;
                            if (!onlyIfAbsent) p.val = value;
                        }
                    }
                }
            }
            if (binCount != 0) {
                if (binCount >= TREEIFY_THRESHOLD)              // 链表长度 >= 8
                    treeifyBin(tab, i); // 注意：若 tab.length < 64，不转红黑树，而是先扩容 tryPresize！
                if (oldVal != null) return oldVal;
                break;
            }
        }
    }
    addCount(1L, binCount); // ⑤ 计数 +1，并检查是否达到扩容阈值
    return null;
}
```

#### 3. 多线程协助扩容：`transfer` 与高低位拆分数学证明

当元素总数达到阈值时，触发 2 倍扩容（`oldCap = n` → `newCap = 2n`）。与 `HashMap` 单线程搬迁不同，`ConcurrentHashMap` 把旧数组按步长 `stride`（最小 16）从高下标往低下标切片，维护一个全局 `transferIndex`。任何写线程在 `putVal` 里撞到 `ForwardingNode`（`hash == MOVED == -1`），都会领取一段 `[bound, nextIndex)` 区间帮着一起搬迁！

**为什么每个旧桶 `i` 里的链表节点，扩容后只会去新表的 `i` 或 `i + n` 两个位置？**

因为容量永远是 2 的幂（设旧容量 $n = 2^k$，新容量 $2n = 2^{k+1}$）：
- 旧下标公式：`hash & (n - 1)`，取 `hash` 的低 $k$ 位；
- 新下标公式：`hash & (2n - 1)`，取 `hash` 的低 $k + 1$ 位。

两者的差别**仅仅在于第 $k$ 位（即 `fh & n` 是 0 还是 1）**！举个具体二进制例子（旧容量 $n = 16 = \text{10000}_2$，新容量 $32$）：

| 键的 `hash` 低 5 位 | 旧下标 `hash & 15` | 高位判断 `hash & 16` | 新下标 `hash & 31` | 归属链表 |
|---|---|---|---|---|
| `00101` | `5` | `0` | `5`（原位 `i`） | `ln`（低位链） |
| `10101` | `5` | `16`（非 0） | `21`（`i + 16`） | `hn`（高位链） |

`transfer()` 锁住旧桶头节点 `f` 后，把旧链表拆成 `ln`（低位链，放到 `nextTab[i]`）和 `hn`（高位链，放到 `nextTab[i + n]`），并利用末尾连续同向节点 `lastRun` 直接复用减少新节点分配；搬完后在旧槽 `tab[i]` 放入 `ForwardingNode`（内部持有 `nextTable` 引用），让后续 `get()` 遇到它直接跳去新表查找，无需加锁！

```mermaid
flowchart LR
    O["旧表 tab[5]\n(搬完后置为 ForwardingNode)"] -->|"hash & 16 == 0"| L["新表 nextTab[5] (低位链 ln)"]
    O -->|"hash & 16 != 0"| H["新表 nextTab[21] (高位链 hn)"]
```

#### 4. 高并发计数与无锁读：`addCount`、`size()` 与 `get()`

- **`addCount()` 与 `size()`**：为了避免所有写线程在更新 `size` 时竞争同一个 `volatile` 变量，`ConcurrentHashMap` 照搬了 `LongAdder` 的思想——维护 `baseCount` + `CounterCell[] counterCells`。`sumCount()` 把 `baseCount` 和所有 `CounterCell` 相加，因此并发写入期间 **`size()` 返回的是近似值**（超 `Integer.MAX_VALUE` 时会截断，推荐用 `mappingCount()` 返回 `long`）。
- **`get()` 为什么完全不需要加锁？**
  1. `table` 用 `volatile` 修饰，且读槽位走 `tabAt(tab, i)`（`Unsafe.getObjectVolatile`），保证看到最新数组引用和桶首节点；
  2. `Node` 的 `val` 和 `next` 字段全部用 `volatile` 修饰，保证链表遍历可见性；
  3. 遇到 `ForwardingNode`（`hash == -1`）直接顺着 `nextTable` 路由到新表查；遇到 `TreeBin`（`hash == -2`）时，如果红黑树正在写旋转，读者会顺着 `TreeBin` 维护的双向链表无锁扫描，不阻塞。

#### 5. 高频避坑清单

1. **为什么禁止 `null` 键和 `null` 值？**  
   单线程 `HashMap` 可以先 `get(k) == null` 再调用 `containsKey(k)` 区分“键不存在”还是“值为 `null`”。但在并发场景下，两次调用之间别的线程可能已经删除或修改了该键，产生了无法消除的二义性；因此 Doug Lea 在 `ConcurrentHashMap` 里直接从源头禁止 `null`。
2. **组合操作并不自动原子**：`if (!map.containsKey(k)) map.put(k, v)` 照样有竞态；即便写成 `map.putIfAbsent(k, createExpensive())`，Java 也会先求值实参，导致白创建对象。应当使用 `computeIfAbsent(k, key -> ...)`。
3. **`computeIfAbsent` 的两个暗坑**：
   - 回调是在**持有该桶（或 `ReservationNode` 占位节点）的 `synchronized` 锁**期间执行的！如果在回调里做慢 RPC，所有哈希冲突落到同一桶的其他键（比如 `"Aa"` 和 `"BB"` 的 `hashCode` 都是 `2112`）都会被 `BLOCKED` 拖死；
   - **严禁在 `computeIfAbsent` 回调里递归更新同一张 `ConcurrentHashMap`**，一旦新键落到同一个桶，会直接引发桶锁自死锁（JDK 9+ 检测后会抛 `IllegalStateException: Recursive update`）。

<!--lab:jc-bins-->

### 10.2 CopyOnWriteArrayList：写时复制与快照读

`CopyOnWriteArrayList` 专为**读极多、写极少**的小集合（如事件监听器列表、路由规则白名单）设计：
- **读操作（`get` / 迭代）**：直接读 `volatile Object[] array`，**完全无锁**；迭代器在创建瞬间拍下当前数组引用快照，遍历途中即便有其他线程增删，也不会抛 `ConcurrentModificationException`（弱一致，读不到遍历开始后的新修改）。
- **写操作（`add` / `set` / `remove`）**：加互斥锁 → `Arrays.copyOf` 复制一份全新的完整数组 → 在新数组上修改 → 把新数组赋给 `volatile array` → 释放锁。

**为什么绝对不能拿 `CopyOnWriteArrayList` 存大列表或高频写数据？**  
每次写入都要整表拷贝，写一次就会产生一份与原数组同等大小的临时内存，高频写会引发剧烈的 **GC 抖动甚至 OOM**。

<!--lab:jc-copy-->

### 10.3 BlockingQueue 阻塞队列家族深度对比

阻塞队列是**生产者-消费者模式**和**线程池任务缓冲**的核心载体。先记牢四组行为完全不同的 API：

| 操作 | 抛出异常 | 返回特殊值 | 一直阻塞 | 超时退出 |
|---|---|---|---|---|
| 插入 | `add(e)` | `offer(e)`（`false`） | `put(e)` | `offer(e, time, unit)` |
| 移除 | `remove()` | `poll()`（`null`） | `take()` | `poll(time, unit)` |
| 检查队首 | `element()` | `peek()`（`null`） | — | — |

下面逐个拆解 5 种面试最高频的并发队列实现机制：

#### 1. `ArrayBlockingQueue`（有界数组 + 单锁双条件）
- 底层是固定长度的**环形数组**（`Object[] items` + `putIndex` + `takeIndex`），内存连续、无节点对象分配，GC 友好。
- 内部用**一把 `ReentrantLock`** 配合 `notEmpty`、`notFull` 两个 `Condition` 控制入队与出队（支持构造时指定公平锁）。因为生产者和消费者共用同一把锁，高并发下入队和出队不能真正并行。

#### 2. `LinkedBlockingQueue`（链表 + 双锁分离 + `AtomicInteger`）
- 底层是单向链表，**默认容量是 `Integer.MAX_VALUE`（几乎无界，线上必须显式传容量！）**。
- **核心亮点——读写锁分离**：内部维护 **`putLock`（入队锁，配 `notFull`）** 和 **`takeLock`（出队锁，配 `notEmpty`）** 两把独立的 `ReentrantLock`，用 **`AtomicInteger count`** 原子维护元素个数！这样只要队列非空非满，入队和出队可以**完全并行执行**，吞吐量高于 `ArrayBlockingQueue`。
- **级联唤醒（Cascading Signal）**：为减少跨锁竞争，`put()` 时只有发现入队前 `count == 0`（说明之前队空，可能有消费者在等）才去拿 `takeLock` 调一次 `notEmpty.signal()`；如果紧接着 `put` 后队列还有剩余空位（`c + 1 < capacity`），由入队方自己顺手 `notFull.signal()` 唤醒下一个等待的生产者。

#### 3. `SynchronousQueue`（零容量直接交接）
- **内部不存储任何元素**（`size()` 永远返回 `0`）：每个 `put` 必须阻塞等待另一个线程调 `take` 手递手接走，反之亦然；没有等待的消费者时，非阻塞 `offer()` 会直接返回 `false`。
- 底层通过无锁 CAS 实现两种模式：默认非公平模式用 **`TransferStack`（LIFO 栈）**，公平模式用 **`TransferQueue`（FIFO 队列）**。`Executors.newCachedThreadPool()` 就用它来做到“来一个任务立刻交接给空闲线程，交接不了就新建线程”。

#### 4. `DelayQueue`（无界延迟队列 + Leader-Follower 模式）
- 底层由 `ReentrantLock` + **`PriorityQueue`（小顶堆，按到期时间排序）** 实现，元素必须实现 `Delayed` 接口，只有堆顶元素已过期（`getDelay <= 0`）才能被 `take()` 取出。
- **Leader-Follower 优化避免惊群**：多个消费者同时 `take()` 时，只有一个线程被选为 `leader`，只由它调 `available.awaitNanos(delay)` 精准睡到堆顶到期时间；其余线程作为 follower 无期限 `await()`。避免所有线程在堆顶到期瞬间同时醒来哄抢。

#### 5. `ConcurrentLinkedQueue`（非阻塞无锁链表）
- 基于经典 **Michael-Scott 无锁队列算法**，全靠 CAS 操作 `head` / `tail` 和节点的 `next` 指针，不阻塞线程。
- **松弛更新（Hops）优化**：每次 `offer` 或 `poll` 并不会立刻 CAS 推进 `tail` / `head`（那样每次操作要两次 CAS），而是允许 `tail` 滞后真实尾节点最多 1~2 跳（`HOPS`），攒够步数再一次性 CAS 推进，大幅降低 CAS 竞争。
- **注意**：`ConcurrentLinkedQueue.size()` **不是 $O(1)$，而是 $O(N)$ 遍历整条链表**！千万别在循环条件里写 `while (queue.size() > 0)`，应该用 `while (!queue.isEmpty())`。

### 10.4 面试追问

- **问：`ConcurrentHashMap` JDK 7 和 JDK 8 最大的区别是什么？**
  - **答**：四点核心变化：① 数据结构从 `Segment + HashEntry` 链表改为 `Node` 数组 + 链表 + 红黑树（桶长 $\ge 8$ 且表长 $\ge 64$ 时树化）；② 锁粒度从 16 个 `Segment` 的 `ReentrantLock` 细化到空桶 `CAS` + 非空桶 `synchronized` 锁头节点；③ 扩容从单线程按 Segment 各自扩容，升级为多线程按 `stride` 分段领取的**协助扩容**；④ 计数从多次尝试累加/加锁，改为类似 `LongAdder` 的 `baseCount + CounterCell[]`。
- **问：`LinkedBlockingQueue` 为什么吞吐通常比 `ArrayBlockingQueue` 高？有什么坑？**
  - **答**：`LinkedBlockingQueue` 用 `putLock` 和 `takeLock` 两把锁配合 `AtomicInteger count` 实现了入队和出队并行，而 `ArrayBlockingQueue` 只有一把全局锁。坑在于 `LinkedBlockingQueue` 无参构造默认容量是 `Integer.MAX_VALUE`，线上如果忘了传有界容量，下游变慢时任务会无限堆积直接把堆内存打爆 OOM。

---

## 11. 线程池 ThreadPoolExecutor 精读

线程池是 Java 后端校招面试的**头号必考源码题**。背出“7 个参数、4 种拒绝策略”只能拿及格分；能讲清 **`ctl` 位运算、核心五步源码链路、`Worker` 为什么继承 AQS 做不可重入锁、以及 `submit` 吞异常的真相**，才算真正读透了 `ThreadPoolExecutor`。

### 11.1 七大核心参数与 `ctl` 32 位状态编码

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4,                                          // 1. corePoolSize：核心线程数（常驻）
    8,                                          // 2. maximumPoolSize：最大线程数（核心 + 救急）
    60L, TimeUnit.SECONDS,                      // 3-4. keepAliveTime + unit：非核心线程空闲存活时间
    new ArrayBlockingQueue<>(100),              // 5. workQueue：有界任务阻塞队列
    Thread.ofPlatform().name("order-", 1).factory(), // 6. threadFactory：自定义命名线程工厂
    new ThreadPoolExecutor.AbortPolicy()        // 7. handler：队列满且线程满时的拒绝策略
);
```

`ThreadPoolExecutor` 把**线程池运行状态（高 3 位）**和**有效工作线程数（低 29 位）**巧妙地打包在同一个 `AtomicInteger ctl` 里，这样一次 CAS 就能同时校验并修改“状态 + 线程数”两个维度：

```java
private final AtomicInteger ctl = new AtomicInteger(ctlOf(RUNNING, 0));
private static final int COUNT_BITS = Integer.SIZE - 3;         // 29 位存线程数（上限约 5.36 亿）
private static final int COUNT_MASK = (1 << COUNT_BITS) - 1;    // 0001_1111_..._1111（低 29 位全 1）

// 高 3 位表示 5 种状态（严格单调递增，方便直接用 < / >= 比较！）
private static final int RUNNING    = -1 << COUNT_BITS; // 111... 接收新任务，处理队列任务
private static final int SHUTDOWN   =  0 << COUNT_BITS; // 000... 不接新任务，继续处理队列剩余任务
private static final int STOP       =  1 << COUNT_BITS; // 001... 不接新任务，不处理队列，中断在跑任务
private static final int TIDYING    =  2 << COUNT_BITS; // 010... 所有任务终止，workerCount=0，准备调 terminated()
private static final int TERMINATED =  3 << COUNT_BITS; // 011... terminated() 执行完毕

// 三个位运算拆包/打包工具
private static int runStateOf(int c)     { return c & ~COUNT_MASK; } // 取高 3 位状态
private static int workerCountOf(int c)  { return c & COUNT_MASK;  } // 取低 29 位线程数
private static int ctlOf(int rs, int wc) { return rs | wc;         } // 合并状态与线程数
```

### 11.2 核心五步源码链路：`execute` → `addWorker` → `runWorker` → `getTask` → `processWorkerExit`

```mermaid
flowchart TD
    A["execute(command)"] --> B{"workerCount < corePoolSize?"}
    B -->|"是"| C["addWorker(command, true)\n创建核心线程直接运行"]
    C -->|"成功"| DONE["任务已交接"]
    C -->|"失败(并发达上限或已关机)"| D{"isRunning 且 workQueue.offer(command)?"}
    B -->|"否"| D
    D -->|"入队成功"| E{"二次检查：已非 RUNNING\n且 remove(command) 成功?"}
    E -->|"是"| REJ["执行 reject(command)"]
    E -->|"否"| F{"workerCount == 0?"}
    F -->|"是"| G["addWorker(null, false)\n补建空壳线程消费队列"]
    F -->|"否"| DONE
    D -->|"队列已满"| H["addWorker(command, false)\n创建非核心(救急)线程直接运行"]
    H -->|"成功"| DONE
    H -->|"失败(达 max 或已关机)"| REJ
```

#### 第 1 步：`execute(Runnable command)`（重点看入队后的二次检查！）

```java
public void execute(Runnable command) {
    if (command == null) throw new NullPointerException();
    int c = ctl.get();
    // 分支 1：当前线程数 < corePoolSize，优先新建核心线程直接跑 command
    if (workerCountOf(c) < corePoolSize) {
        if (addWorker(command, true)) return;
        c = ctl.get(); // 创建失败（可能别的线程抢先建满，或刚好 shutdown），重读最新 ctl
    }
    // 分支 2：池仍在 RUNNING，尝试把任务非阻塞 offer 进队列
    if (isRunning(c) && workQueue.offer(command)) {
        int recheck = ctl.get();
        // 二次检查（极其关键！）：入队瞬间可能刚好被其他线程 shutdown() 了
        // 如果已非 RUNNING 且成功把刚放进去的任务撤回，就走拒绝策略
        if (!isRunning(recheck) && remove(command))
            reject(command);
        // 如果此时恰好所有工作线程都死光/退出了（如 corePoolSize=0 或超时回收），
        // 必须补建一个 firstTask=null 的救急线程去消费队列，否则队列里的任务会永远饿死！
        else if (workerCountOf(recheck) == 0)
            addWorker(null, false);
    }
    // 分支 3：队列满了（或非 RUNNING），尝试在 maximumPoolSize 内建救急线程直接跑 command
    else if (!addWorker(command, false))
        reject(command); // 线程也满了，触发拒绝策略
}
```

> **反直觉细节**：注意分支 3！当队列已满、新任务进来触发新建救急线程时，**新任务会作为 `firstTask` 被救急线程立刻执行，直接插队绕过了队列里苦等的老任务**！

<!--lab:jc-admit-->

#### 第 2 步：`addWorker(Runnable firstTask, boolean core)`

`addWorker` 分上下两段：
1. **外层双循环（无锁 CAS）**：先检查线程池状态（非 `RUNNING` 且不能再建线程直接返回 `false`），再检查线程数是否超过上限（`core ? corePoolSize : maximumPoolSize`），通过后用 `compareAndIncrementWorkerCount(c)` 把 `ctl` 的线程数 `+1`，跳出循环。
2. **创建并启动 `Worker`（加 `mainLock`）**：
   - `new Worker(firstTask)`，内部调用 `threadFactory.newThread(this)`（注意把 `Worker` 自己作为 `Runnable` 传给 `Thread`）；
   - 获取 `mainLock`（`ReentrantLock`），再次确认状态后把 `w` 加入 `HashSet<Worker> workers`；
   - 释放 `mainLock`，调用 `t.start()` 启动线程（如果启动失败，回滚 `workers` 移除并减 `ctl` 计数）。

#### 第 3 步：`runWorker(Worker w)` 与为什么 `Worker` 要继承 AQS

`Thread.start()` 启动后，调用 `Worker.run()`，直接委托给 `runWorker(this)`：

```java
final void runWorker(Worker w) {
    Thread wt = Thread.currentThread();
    Runnable task = w.firstTask;
    w.firstTask = null;
    w.unlock(); // ① 初始 state = -1，先 unlock() 置为 0，此后才允许响应中断！
    boolean completedAbruptly = true; // 标记是否因业务代码抛未捕获异常而意外退出
    try {
        // 核心复用循环：先跑自带的 firstTask，跑完后不断从 getTask() 阻塞拉取新任务
        while (task != null || (task = getTask()) != null) {
            w.lock(); // ② 干活前加锁（标记自己为“忙碌态”！）
            // 如果池已进入 STOP 及以上状态，确保当前线程被中断
            if ((runStateAtLeast(ctl.get(), STOP) ||
                 (Thread.interrupted() && runStateAtLeast(ctl.get(), STOP))) &&
                !wt.isInterrupted())
                wt.interrupt();
            try {
                beforeExecute(wt, task); // 扩展钩子
                try {
                    task.run();          // 真正执行用户任务
                    afterExecute(task, null);
                } catch (Throwable ex) {
                    afterExecute(task, ex);
                    throw ex;            // 抛出给外层，会导致当前 Worker 死亡并由 processWorkerExit 补新线程
                }
            } finally {
                task = null;
                w.completedTasks++;
                w.unlock();              // ③ 干完活解锁（重新变为“空闲态”）
            }
        }
        completedAbruptly = false;       // 正常退出循环（getTask 返回 null）
    } finally {
        processWorkerExit(w, completedAbruptly); // ④ 销毁登记与替补机制
    }
}
```

**面试必考灵魂拷问：为什么 `Worker` 要继承 AQS 实现一把“不可重入锁”，而不是直接用 `ReentrantLock`？**  
为了精准区分**“空闲线程”**和**“正在跑任务的忙碌线程”**！
- 调用 `shutdown()` 或 `setCorePoolSize()` 时，线程池会调用 `interruptIdleWorkers()`——它遍历所有 `Worker` 并尝试 **`w.tryLock()`**：
  - 如果某个 `Worker` 正在执行任务，它在 `runWorker` 里已经先 `w.lock()` 把 `state` 改成了 `1`，**`tryLock()` 会失败**，因此绝不会在半路粗暴打断正在干活的业务线程！
  - 如果某个 `Worker` 正阻塞在 `getTask()` 的 `workQueue.take()` 上，此时它没持锁（`state == 0`），`tryLock()` 成功，立刻 `t.interrupt()` 把它安全叫醒回收。
- **为什么必须“不可重入”？** 因为如果用户在正在运行的任务里调用了 `pool.setCorePoolSize()`（内部会调 `interruptIdleWorkers()`），如果是可重入锁，当前线程自己就会重入 `w.tryLock()` 成功，结果**把自己给中断了**！设计成不可重入锁，恰好屏蔽了这个自伤场景。此外 `Worker` 构造时将 `state` 设为 `-1`，在真正进入 `runWorker` 执行 `w.unlock()` 之前，任何 `tryLock()` 都会失败，防止线程刚创建还没开跑就被中断。

#### 第 4 步：`getTask()`（线程如何保活与超时销毁？）

```java
private Runnable getTask() {
    boolean timedOut = false; // 上一轮 poll 是否超时
    for (;;) {
        int c = ctl.get();
        int rs = runStateOf(c);
        // 池已 STOP，或池已 SHUTDOWN 且队列已空：不再领活，扣减计数并返回 null 让线程自然消亡
        if (rs >= SHUTDOWN && (rs >= STOP || workQueue.isEmpty())) {
            decrementWorkerCount();
            return null;
        }
        int wc = workerCountOf(c);
        // 决定当前线程是否需要超时淘汰：允许核心线程超时 OR 当前线程数 > corePoolSize
        boolean timed = allowCoreThreadTimeOut || wc > corePoolSize;

        if ((wc > maximumPoolSize || (timed && timedOut))
            && (wc > 1 || workQueue.isEmpty())) {
            if (compareAndDecrementWorkerCount(c))
                return null; // CAS 扣减成功，返回 null 结束 runWorker 循环，线程自然退出！
            continue;
        }
        try {
            // 精髓：超编线程用 poll(keepAliveTime) 限时等，核心线程用 take() 死等！
            Runnable r = timed ?
                workQueue.poll(keepAliveTime, TimeUnit.NANOSECONDS) :
                workQueue.take();
            if (r != null) return r;
            timedOut = true; // poll 返回 null，标记超时，下一轮循环走上面的淘汰逻辑
        } catch (InterruptedException retry) {
            timedOut = false; // 被中断唤醒（如 shutdown/缩容），重回循环检查最新状态
        }
    }
}
```

> **彻底打破误解**：线程池内部**根本没有把线程区分为“核心线程对象”和“非核心线程对象”**！所有 `Worker` 一视同仁，只是谁在 `getTask()` 时看到 `wc > corePoolSize` 就走 `poll(keepAliveTime)`，谁先超时扣减掉多余名额谁就退出，剩下的自动留下当“核心线程”。

#### 第 5 步：`processWorkerExit` 与 `FutureTask` 吞异常陷阱

- 当 `runWorker` 退出时进入 `processWorkerExit(w, completedAbruptly)`：从 `workers` 集合移除当前 `Worker`，累加完成数，调用 `tryTerminate()` 推进停机状态。如果 `completedAbruptly == true`（说明任务抛了未捕获异常导致线程死掉），线程池会**重新调用 `addWorker(null, false)` 补建一个新线程**顶上！
- **`execute()` vs `submit()` 的异常处理天壤之别**：
  - **`execute(Runnable)`**：任务抛出未捕获异常会直接打断 `runWorker`，把异常栈打印到 `UncaughtExceptionHandler`（默认控制台），然后销毁并重建该线程。
  - **`submit(Runnable / Callable)`**：底层把任务包装成 **`FutureTask`** 再交给 `execute()`。`FutureTask.run()` 内部有 `try-catch (Throwable ex)`，会把异常悄悄捕获并存进自己的 `outcome` 字段，**对外完全不抛、控制台零日志、线程也正常存活**！如果你调了 `submit()` 却忘了调 `future.get()`，线上任务就会**悄无声息地持续失败，连报错日志都找不到**！

### 11.3 四种拒绝策略与 `Executors` 禁用原因

| 策略 | 行为 | 适用场景与隐患 |
|---|---|---|
| `AbortPolicy`（默认） | 直接抛出 `RejectedExecutionException` | 核心强一致交易（如订单/支付），快速失败配合监控告警 |
| `CallerRunsPolicy` | 由**提交任务的调用线程**亲自同步执行 | 允许背压降速的后台任务；**切忌用于 Tomcat/Netty IO 线程**，慢任务会直接把入口网关拖死 |
| `DiscardPolicy` | 静默丢弃新任务，不抛异常 | 可容忍丢弃的非核心埋点；**配合 `submit()` 会导致 `future.get()` 永久挂死！** |
| `DiscardOldestPolicy` | 丢弃队列头部最老的未执行任务，再重试入队 | 只关心最新状态的实时快照推送（同样可能导致老 `Future` 永不完成） |

<!--lab:jc-reject-->

**阿里《Java 开发手册》为什么严禁使用 `Executors` 快捷工厂？**
- `newFixedThreadPool` / `newSingleThreadExecutor`：使用无参 `LinkedBlockingQueue`（容量 `Integer.MAX_VALUE`），任务堆积直接 OOM；
- `newCachedThreadPool` / `newScheduledThreadPool`：`maximumPoolSize = Integer.MAX_VALUE`，并发突增会疯狂创建成千上万个线程导致栈内存 OOM 或 CPU 上下文切换打满。

此外使用 `ScheduledThreadPoolExecutor` 执行 `scheduleAtFixedRate` / `scheduleWithFixedDelay` 时，**如果周期任务抛出未捕获异常，后续所有周期调度会被静默终止**，务必在任务体最外层做好 `try-catch`。

### 11.4 优雅停机与状态流转

```mermaid
stateDiagram-v2
    RUNNING --> SHUTDOWN: shutdown()
    RUNNING --> STOP: shutdownNow()
    SHUTDOWN --> STOP: shutdownNow()
    SHUTDOWN --> TIDYING: 队列空且 workerCount == 0
    STOP --> TIDYING: workerCount == 0
    TIDYING --> TERMINATED: terminated() 钩子执行完
```

标准优雅停机模板：
```java
pool.shutdown(); // 1. 停止接收新任务，等待已提交和队列中的任务执行完毕
try {
    if (!pool.awaitTermination(30, TimeUnit.SECONDS)) { // 2. 限时等待排空
        List<Runnable> dropped = pool.shutdownNow();    // 3. 超时强停：中断在跑线程，取出未执行任务做补偿记录
        log.warn("强制关闭线程池，丢弃未执行任务数={}", dropped.size());
        pool.awaitTermination(10, TimeUnit.SECONDS);
    }
} catch (InterruptedException e) {
    pool.shutdownNow();
    Thread.currentThread().interrupt();
}
```

<!--lab:jc-shutdown-->

### 11.5 面试追问

- **问：线程池里核心线程能被回收吗？**
  - **答**：默认不会（核心线程在 `getTask()` 中走 `workQueue.take()` 阻塞等待），但调用 `pool.allowCoreThreadTimeOut(true)` 后，核心线程也会走 `workQueue.poll(keepAliveTime)`，空闲超时后同样会被回收至 0。
- **问：如何动态调整线上线程池的参数？**
  - **答**：`ThreadPoolExecutor` 原生暴露了 `setCorePoolSize()`、`setMaximumPoolSize()`、`setKeepAliveTime()` 和 `setRejectedExecutionHandler()`，可结合配置中心（如 Nacos/Apollo）热更新（注意调大 `corePoolSize` 时要保证 `core <= max`，否则抛 `IllegalArgumentException`）。标准 `ArrayBlockingQueue` 容量不可变，动态调队列容量通常需要自定义可修改 `capacity` 字段的 `ResizableCapacityLinkedBlockingQueue`（参考美团动态线程池方案）。

---

## 12. ThreadLocal 与内存泄漏

`ThreadLocal` 提供了“线程封闭（Thread Confinement）”能力：每个线程拥有自己独立的变量副本，互不干扰，天然免锁。常见于透传用户会话、全链路 `traceId`、数据库事务连接绑定（Spring `TransactionSynchronizationManager`）以及非线程安全工具类（如旧版 `SimpleDateFormat`）。

### 12.1 底层存储与 `ThreadLocalMap` 开放寻址法

很多人第一反应以为 `ThreadLocal` 内部维护了一个 `Map<Thread, Object>`，其实**正好相反**！

```mermaid
flowchart LR
    T["Thread 实例 (当前线程)"] -->|"强引用 threadLocals"| M["ThreadLocalMap"]
    M -->|"强引用 table[]"| E["Entry (extends WeakReference)"]
    E -.->|"弱引用 (super(k))"| K["ThreadLocal 实例 (Key)"]
    E -->|"强引用 value"| V["业务上下文对象 (Value)"]
```

每个 `Thread` 对象内部都有一个成员变量 `ThreadLocal.ThreadLocalMap threadLocals`。调用 `tl.set(val)` 时，实际上是取出**当前线程的 `ThreadLocalMap`**，以 `tl` 自身为 Key、以 `val` 为 Value 存入表中。

**为什么 `ThreadLocalMap` 用“开放寻址法（线性探测）”而不用 `HashMap` 的拉链法？**
1. 每个线程通常只有寥寥几个 `ThreadLocal` 变量，哈希冲突概率低；开放寻址没有 `Node` 链表指针开销，数组内存连续、CPU 缓存命中率更高；
2. 为了把槽位分布打散，`ThreadLocal` 每次构造时通过 `nextHashCode` 累加魔数 **`0x61c88647`（斐波那契散列黄金分割数）**，在 2 的幂次长度表里能极其均匀地分散下标，几乎不撞槽。

**线性探测的清理细节（`expungeStaleEntry`）**：  
假设理想下标为 6 的三个键 `K1`、`K2`、`K3` 依次占了槽位 `6`、`7`、`0`（槽 `1` 为空）。某次 GC 回收了弱引用的 `K2`，此时槽 `7` 变成 `key == null` 的过期 Entry。后续查找 `K3` 时从 `6 → 7` 撞见过期槽，会触发 **`expungeStaleEntry(7)`**：
- 不能简单把槽 `7` 置为 `null` 就走人！否则下次查 `K3` 从 `6` 出发遇到 `7 == null` 就会提前终止查找，导致明明在槽 `0` 的 `K3` 凭空失踪！
- `expungeStaleEntry` 会先清空槽 `7` 的 `value` 和槽位，然后**继续向后探测直到遇到真正的空槽**，途中顺带清理其他过期槽，并把存活的 `K3` 重新哈希（Rehash）往前挪到刚腾出的槽 `7`，保证探测链不断裂。

<!--lab:jc-local-->

### 12.2 为什么会内存泄漏与数据串用？

把两类线上最常见的 `ThreadLocal` 事故彻底分开：

1. **事故一：弱引用 Key 回收引发的 Value 内存泄漏**  
   如果 `ThreadLocal` 对象没有被外部强引用（比如在方法内局部 `new ThreadLocal<>()`），方法结束后栈引用消失，GC 回收掉 `Entry` 的弱引用 Key，导致出现 **`Entry(null, value)`**。  
   在普通短命线程里，线程销毁后整个 `ThreadLocalMap` 会被一起回收；但在**线程池**中，核心线程常驻永不销毁，强引用链 **`存活 Thread → ThreadLocalMap → Entry → Value`** 永远不断！虽然 `ThreadLocalMap` 在后续 `get`/`set`/`remove` 时会顺带触发启发式清理（`expungeStaleEntry` / `cleanSomeSlots`），但如果这个空闲线程长期不再触发该表操作，大对象 Value 就会一直滞留堆内存引发 OOM。
2. **事故二：线程池复用的“脏数据串用”（生产危害更大！）**  
   即便你把 `ThreadLocal` 声明为 `static final`（Key 永不回收），如果请求 A 往 `USER_CTX` 塞了管理员身份、处理完却忘了 `remove()`，下一个复用同一工作线程的普通用户请求 B 就会读到管理员身份，造成严重的**越权事故**！

**为什么 Key 必须设计成弱引用，而不是强引用？**  
如果 Key 是强引用，哪怕业务方把 `tl = null` 打算彻底废弃这个 `ThreadLocal`，线程只要不死，Key 和 Value 就**永远**无法被回收；做成弱引用至少多了一层兜底保障——Key 被 GC 后，下次 `ThreadLocalMap` 读写时能识别出 `key == null` 并顺带把 Value 清理掉。

**黄金使用规范（缺一不可）**：
```java
private static final ThreadLocal<UserContext> CTX = new ThreadLocal<>();

public void handleRequest(UserContext user) {
    CTX.set(user);
    try {
        doBusiness();
    } finally {
        CTX.remove(); // 必须在 finally 中清理，同时根治内存泄漏与线程复用串数据！
    }
}
```

<!--lab:jc-retain-->

### 12.3 跨线程传递与 JDK 25 正式特性 `ScopedValue`

- **`InheritableThreadLocal` 的局限**：只在 `new Thread()` 创建子线程那一瞬间把父线程的 Map 浅拷贝给子线程。**在线程池里完全失效**——工作线程早就提前建好了，后续 `pool.submit()` 根本不会触发创建和拷贝！
- **线程池场景的两种解法**：
  1. **手动包装 `Runnable`/`Callable`**：在提交线程（父线程）捕获上下文快照 → 在工作线程执行前 `set(snapshot)`（先保存旧值 `previous`）→ `finally` 中恢复 `previous`（不要粗暴 `remove()`，防止 `CallerRunsPolicy` 在父线程同步执行时把父线程自己的上下文擦掉！）。
  2. **阿里 `TransmittableThreadLocal`（TTL）**：通过 `TtlExecutors.getTtlExecutorService(pool)` 或 Java Agent 字节码增强，自动完成“提交时捕获 → 执行时重放 → 结束时恢复”。

- **面向虚拟线程的现代替代：`ScopedValue`（JDK 21 预览，JDK 25 [JEP 506](https://openjdk.org/jeps/506) 正式发布）**  
  虚拟线程可能有数百万个，每个线程都挂一份可变 `ThreadLocalMap` 内存开销极大，且容易忘 `remove()`。`ScopedValue` 提供**不可变、有严格词法作用域**的上下文绑定，退出作用域自动解绑，且能无缝自动继承给 `StructuredTaskScope` 派生的子虚拟线程：

```java
// JDK 25 正式 API（JDK 21-24 需 --enable-preview）
public class ScopedTraceDemo {
    static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE_ID, "trace-outer").run(() -> {
            System.out.println("外层: " + TRACE_ID.get());
            // 支持嵌套重绑定，退出内层自动恢复外层值，无需手写 try-finally remove()
            ScopedValue.where(TRACE_ID, "trace-inner").run(() ->
                System.out.println("内层: " + TRACE_ID.get())
            );
            System.out.println("恢复: " + TRACE_ID.get());
        });
        System.out.println("作用域外是否绑定: " + TRACE_ID.isBound()); // false
    }
}
```

### 12.4 面试追问

- **问：既然 `ThreadLocal` 声明成 `static final` 后 Key 不会被回收，是不是就不用 `remove()` 了？**
  - **答**：恰恰相反，**更必须 `remove()`**！Key 永不被回收意味着 `Entry` 永远不会变成过期槽，线程池里的工作线程只要复用，上一次请求的 Value 就会一直挂在那里：一是导致下一个请求读到上一个用户的**脏数据（串号越权）**，二是线程空闲期间大对象 Value 一直无法被 GC 回收。

---

## 13. 并发工具类

JUC 在 AQS 之上封装了五个高频协同工具类，解决“等待事件、多人对齐、限制并发、动态分阶段、双人交换”五类典型协作问题。

| 工具类 | 核心语义 | 可否复用 | 底层核心 |
|---|---|---|---|
| `CountDownLatch` | 一个或多个线程等 N 个事件倒计数归零 | **一次性**（归零常开） | AQS 共享模式（`state = count`） |
| `CyclicBarrier` | N 个线程互相等待，全部到齐后一起放行 | **可循环多轮** | `ReentrantLock` + `Condition` + 分代 `Generation` |
| `Semaphore` | 限制同时访问稀缺资源的线程并发数 | **可反复借还** | AQS 共享模式（`state = permits`） |
| `Phaser` | 支持动态注册/注销参与者的多阶段屏障 | **可多阶段循环** | 无锁 CAS 状态位 + 分层树 |
| `Exchanger` | 两个线程到达汇合点时原子交换各自持有的对象 | **可反复交换** | 无锁槽位 / 消除数组 |

### 13.1 CountDownLatch：倒计数门闩

两种经典用法：① **主线程等全部子任务收工**（`new CountDownLatch(N)`，子任务在 `finally` 里 `countDown()`，主线程 `await()`）；② **发令枪起跑**（`new CountDownLatch(1)`，所有压测线程先 `await()`，主线程一声 `countDown()` 全部同时开跑）。

```java
import java.util.concurrent.*;

public class WarmupLatchDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch done = new CountDownLatch(3);
        try (ExecutorService pool = Executors.newFixedThreadPool(3)) {
            for (int i = 0; i < 3; i++) {
                int id = i;
                pool.execute(() -> {
                    try {
                        System.out.println("加载模块 " + id);
                    } finally {
                        done.countDown(); // 必须放 finally，防止异常导致主线程死等！
                    }
                });
            }
            if (!done.await(5, TimeUnit.SECONDS)) { // 生产一律带超时！
                throw new TimeoutException("模块加载超时");
            }
            System.out.println("全部加载完成，开始对外服务");
        }
    }
}
```

**两个坑**：① `countDown()` 没放 `finally`（或者提交阶段被拒绝策略拒掉导致任务根本没跑），主线程不带超时就会永久挂死；② `CountDownLatch` 计数归零后无法重置，需要多轮同步请换 `CyclicBarrier`。

<!--lab:jc-latch-->

### 13.2 CyclicBarrier：可循环屏障与 `barrierAction`

`CyclicBarrier(int parties, Runnable barrierAction)` 让 `parties` 个线程各自干完本轮活后在 `await()` 处停下，**最后一个到达的线程在放行大家之前会先同步执行 `barrierAction`**（天然适合做本轮数据汇总），随后所有人一起进入下一轮。

```java
import java.util.concurrent.*;

public class RoundsBarrierDemo {
    public static void main(String[] args) throws Exception {
        int[] shardSum = new int[2];
        CyclicBarrier barrier = new CyclicBarrier(2, () ->
            System.out.println("本轮汇总 = " + (shardSum[0] + shardSum[1]))
        );
        try (ExecutorService pool = Executors.newFixedThreadPool(2)) {
            Runnable worker0 = () -> runRounds(0, shardSum, barrier);
            Runnable worker1 = () -> runRounds(1, shardSum, barrier);
            Future<?> f0 = pool.submit(worker0), f1 = pool.submit(worker1);
            f0.get(); f1.get();
        }
    }

    static void runRounds(int idx, int[] shardSum, CyclicBarrier barrier) {
        try {
            for (int r = 1; r <= 3; r++) {
                shardSum[idx] = (idx == 0 ? r : r * 10);
                barrier.await(5, TimeUnit.SECONDS); // 两人都到了才执行汇总并进入下一轮
            }
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }
}
```

**避坑**：① 如果线程池里的可用线程数小于 `parties`（比如 2 人屏障放进单线程池），先到的人占住线程等不到同伴，立刻死锁；② 只要有一个参与者超时、被中断或 `barrierAction` 抛异常，当前代会被标记为破损，其余等待者都会收到 `BrokenBarrierException`。

<!--lab:jc-barrier-->

### 13.3 Semaphore：并发度限流器

`Semaphore` 维护一组许可（`permits`），用于限制**同时访问稀缺资源（数据库连接、外部限流接口、GPU 槽位）的在途并发数**：

```java
Semaphore seats = new Semaphore(4, true); // 4 个并发席位，可选公平排队

if (!seats.tryAcquire(50, TimeUnit.MILLISECONDS)) {
    throw new TimeoutException("下游并发已满，快速失败");
}
try {
    callDownstream();
} finally {
    seats.release(); // 必须放 finally，且不能在未 acquire 成功时误调 release！
}
```

**三个必须讲清的细节**：
1. **并发数 $\neq$ QPS 速率**：4 个许可、每次调用耗时 10ms，吞吐上限是 400 QPS；如果下游抖动变慢到 1s，吞吐就自动降到 4 QPS。限制“每秒最多 N 次请求”要用令牌桶/滑动窗口，而不是 `Semaphore`。
2. **`release()` 不校验所有者**：即使没有调用过 `acquire()`，多调一次 `release()` 也会把许可总数偷偷加到超过初始值！因此 `tryAcquire` 必须写在 `try` 块外面。
3. **无参 `tryAcquire()` 会绕过公平性**：即便构造了 `new Semaphore(2, true)` 公平信号量，无参 `tryAcquire()` 仍会直接插队；要遵守公平排队需调用 `tryAcquire(0, TimeUnit.NANOSECONDS)`。

<!--lab:jc-permits-->

### 13.4 Phaser 与 Exchanger 速览

- **`Phaser`**：可以看作增强版 `CyclicBarrier` + `CountDownLatch`，支持运行时通过 `register()` / `arriveAndDeregister()` 动态增减参与者，并按 `phase` 编号跨越多阶段协同。
- **`Exchanger<V>`**：两个线程各自携带一个对象（如生产者的满缓冲区与消费者的空缓冲区）调用 `exchange(buf)`，双方到齐后**原子互换引用**（零数据拷贝）。交出引用后绝不能再继续修改旧对象。

### 13.5 面试追问

- **问：`CountDownLatch` 和 `CyclicBarrier` 的核心区别是什么？**
  - **答**：① **角色不同**：`CountDownLatch` 通常是“1 个（或几个）裁判等 N 个选手完赛”，调用 `countDown()` 的线程不阻塞；`CyclicBarrier` 是“N 个选手互相等齐再一起出发”，所有参与者在 `await()` 处阻塞；② **复用性不同**：`CountDownLatch` 是一次性的，`CyclicBarrier` 可循环多轮并支持每轮回调 `barrierAction`；③ **底层实现不同**：`CountDownLatch` 直接基于 AQS 共享模式，`CyclicBarrier` 基于 `ReentrantLock` + `Condition`。

---

## 14. CompletableFuture 与异步编程

传统的 `Future.get()` 虽然能拿异步结果，但只能阻塞死等，无法把多个异步调用（如并行查用户信息、查风控、查优惠券再合并返回）优雅地编排成依赖图。JDK 8 引入的 **`CompletableFuture`** 结合了 `Future` 与 `CompletionStage`，支持非阻塞回调、流式组合与集中异常处理。

### 14.1 依赖编排：核心方法辨析

假设一次请求需要并行查“规则”和“历史记录”，规则返回后再异步调用评测服务，最后把新成绩与历史成绩取最大值：

```mermaid
flowchart LR
    K["请求参数"] --> R["异步查规则"]
    K --> H["异步查历史"]
    R -->|"thenCompose"| J["异步评测"]
    J -->|"thenCombine"| C["取最大值"]
    H --> C
    C -->|"whenComplete"| O["返回响应"]
```

```java
import java.util.concurrent.*;

public class AsyncPipelineDemo {
    static CompletableFuture<Integer> judgeAsync(int weight, Executor cpuPool) {
        return CompletableFuture.supplyAsync(() -> weight * 20, cpuPool);
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService ioPool = Executors.newFixedThreadPool(2);
             ExecutorService cpuPool = Executors.newFixedThreadPool(2)) {

            CompletableFuture<String> ruleFuture =
                CompletableFuture.supplyAsync(() -> "4", ioPool);
            CompletableFuture<Integer> historyFuture =
                CompletableFuture.supplyAsync(() -> 75, ioPool);

            // thenApply 做同步转换 (String -> Integer)
            // thenCompose 做异步扁平串联 (Integer -> CompletableFuture<Integer>)
            CompletableFuture<Integer> scoreFuture = ruleFuture
                .thenApply(Integer::parseInt)
                .thenCompose(w -> judgeAsync(w, cpuPool));

            // thenCombine 等两个并行分支都完成后合并结果
            CompletableFuture<Integer> bestFuture = scoreFuture
                .thenCombine(historyFuture, Math::max)
                .exceptionally(ex -> {
                    System.err.println("链路失败降级: " + ex.getCause());
                    return 0;
                });

            System.out.println("最终成绩 = " + bestFuture.get(5, TimeUnit.SECONDS));
        }
    }
}
```

**三个最常考的方法对比**：
1. **`thenApply` vs `thenCompose`**：前者相当于 Stream 的 `map`（`T -> U`），如果回调里返回另一个 `CompletableFuture`，会嵌套成 `CompletableFuture<CompletableFuture<U>>`；后者相当于 `flatMap`（`T -> CompletionStage<U>`），自动拍平串联下一个异步阶段。
2. **不带 `Async` vs 带 `Async` 后缀**：
   - 不带 `Async`（如 `thenApply`）：如果上游已经完成，**直接由当前调用线程同步执行**；如果上游还没完成，由**完成上游任务的那个线程**接着执行。
   - 带 `Async` 且**不传 `Executor`**（如 `thenApplyAsync(fn)`）：提交到默认的 **`ForkJoinPool.commonPool()`**！**生产大坑**：`commonPool` 是整个 JVM 共享的 CPU 密集型池（线程数通常为核数 - 1），一旦你在里面跑阻塞 DB/HTTP 调用，会把同进程里所有 `parallelStream()` 和其他模块的异步任务一起拖垮！**线上凡是涉及阻塞 IO，一律显式传入自定义隔离线程池**。
3. **`allOf` vs `anyOf`**：
   - `allOf(f1, f2, ...)` 返回 `CompletableFuture<Void>`，等所有任务都结束（哪怕其中一个先异常，也默认等全部结束），取值需再从各个子 Future 上 `join()`；
   - `anyOf(f1, f2, ...)` 返回最先完成的那个结果——注意**最先完成的也可能是异常**，不是“第一个成功”！

<!--lab:jc-future-->

### 14.2 异常传播与处理

`CompletableFuture` 链路中任何一环抛出异常，后续所有正常回调（`thenApply`/`thenAccept`）都会被跳过，异常沿着依赖边一直向后透传，直到遇到异常处理节点：

| 方法 | 接收参数 | 是否能修改返回值 | 典型用途 |
|---|---|---|---|
| `exceptionally(fn)` | 仅异常 `Throwable` | 是（异常时返回降级值） | 类似 `catch`，失败兜底 |
| `handle(biFn)` | `(结果 v, 异常 ex)` | 是（成败都可转换新类型） | 统一包装返回体或错误码 |
| `whenComplete(biConsumer)` | `(结果 v, 异常 ex)` | **否**（保留原结果或原异常） | 类似 `finally`，记录日志/监控指标 |

注意取值异常包装差异：`get()` 抛受检异常 `ExecutionException`，`join()` 抛非受检异常 `CompletionException`，业务真实异常藏在 **`ex.getCause()`** 里。此外 `whenComplete` 中如果原阶段已经失败、观察回调自己又抛了新异常，默认优先保留上游原始异常（原异常通过 `addSuppressed` 挂载次级异常）。

<!--lab:jc-recover-->

### 14.3 ForkJoinPool 与工作窃取（Work-Stealing）

`ForkJoinPool`（`CompletableFuture` 默认池、`parallelStream` 底层引擎）专为**可递归拆分的 CPU 密集型大任务**（分治算法）设计，核心亮点是**工作窃取算法**：

```text
Worker 1 私有双端队列：[ T1 | T2 | T3 ]  ◀── Worker 1 自己从队尾(bottom) LIFO push / pop（局部性好，几乎无锁）
                        ▲
                        └── 空闲的 Worker 2 从队头(top) FIFO steal 窃取大任务（减少头尾竞争！）
```

- 每个工作线程维护一个**私有的双端队列（WorkQueue）**；
- 自己拆分出的子任务从**队尾（bottom）**压入和弹出（LIFO），刚拆出的热数据还在 CPU L1 缓存里，局部性极佳；
- 当某个线程自己的队列空了，它会随机找其他忙碌线程的队列，从**队头（top）**窃取最老（粒度最大）的任务来执行（FIFO），头尾分离极大减少了 CAS 竞争。

```java
import java.util.concurrent.*;

public class ForkJoinSumDemo extends RecursiveTask<Long> {
    private static final int THRESHOLD = 10_000;
    private final long start, end; // 左闭右开 [start, end)

    public ForkJoinSumDemo(long start, long end) {
        this.start = start; this.end = end;
    }

    @Override
    protected Long compute() {
        if (end - start <= THRESHOLD) {
            long sum = 0;
            for (long i = start; i < end; i++) sum += i;
            return sum;
        }
        long mid = (start + end) >>> 1;
        ForkJoinSumDemo left  = new ForkJoinSumDemo(start, mid);
        ForkJoinSumDemo right = new ForkJoinSumDemo(mid, end);
        left.fork();                       // 只把左半边异步压入队列
        long rightAns = right.compute();   // 当前线程直接算右半边，避免浪费线程！
        return rightAns + left.join();     // 最后再等待左半边结果
    }

    public static void main(String[] args) {
        try (ForkJoinPool pool = new ForkJoinPool(4)) {
            System.out.println(pool.invoke(new ForkJoinSumDemo(1, 100_001)));
        }
    }
}
```

**避坑**：一定要先 `left.fork()`、当前线程 `right.compute()`、最后 `left.join()`。如果写成 `left.fork(); left.join(); right.compute();` 就完全退化成单线程串行了！

<!--lab:jc-steal-->

### 14.4 面试追问

- **问：为什么 `CompletableFuture` 生产环境不建议用默认的 `commonPool`？**
  - **答**：`ForkJoinPool.commonPool()` 是整个 JVM 进程全局共享的，默认并行度仅为 `CPU 核数 - 1`，设计目标是短平快的 CPU 计算。如果把慢 HTTP/DB 阻塞 IO 放进去，很快会把公共池线程全部占满，连带拖垮同进程里其他业务模块的 `CompletableFuture` 和 `parallelStream()`。必须为不同业务/IO 类型配置独立的自定义 `ThreadPoolExecutor`。

---

## 15. 死锁、活锁与饥饿

安全性保证了“不错算”，**活性（Liveness）**保证“程序能往前走”。多线程最常见的三大活性故障分别是死锁、活锁与饥饿。

### 15.1 死锁的四必要条件与经典复现

**死锁（Deadlock）**：两个或多个线程互相持有对方下一步所需的独占资源，又都在死等对方释放，导致所有参与者永久停滞。产生死锁必须同时满足 **Coffman 四条件**：
1. **互斥**：资源一次只能被一个线程占用；
2. **持有并等待**：线程持有至少一个资源，同时等待获取其他被占用的资源；
3. **不可剥夺**：已获得的资源只能由持有者主动释放，不能被外界强行抢走；
4. **循环等待**：存在一条首尾相连的等待环路（$T_1$ 等 $T_2$，$T_2$ 等 $T_1$）。

```mermaid
flowchart LR
    A["线程 A (结算)"] -->|"等待"| L2["锁 B (订单锁)"]
    L2 -->|"持有者"| B["线程 B (撤销)"]
    B -->|"等待"| L1["锁 A (账户锁)"]
    L1 -->|"持有者"| A
```

### 15.2 预防死锁的工程解法：全局排序与 `tieLock` 破局

只要破坏 Coffman 四条件中的任意一个，死锁就绝对不可能发生。在业务代码里最常用、最零成本的是**破坏“循环等待”——全局统一加锁顺序**。

比如经典转账问题 `transfer(Account from, Account to, long amount)`：线程 1 执行 `transfer(A, B, 100)`，线程 2 同时执行 `transfer(B, A, 50)`。如果直接先锁 `from` 再锁 `to`，立刻死锁！

- **优先方案**：按账户全局唯一不可变主键 `account.id` 升序加锁（先锁 `id` 小的，再锁 `id` 大的）。
- **无唯一 ID 时的经典破局——`System.identityHashCode` + `tieLock`**：如果对象没有业务唯一主键，只能按 `System.identityHashCode` 排序；但极小概率下两个不同对象的 `identityHashCode` 会发生哈希碰撞相等！此时必须引入第三把全局加时赛锁 **`tieLock`** 保证两者仍按同一顺序加锁：

```java
public class SafeTransfer {
    private static final Object TIE_LOCK = new Object();

    static void transfer(Account from, Account to, long amount) {
        if (from == to) return; // 自转账直接返回
        int fromHash = System.identityHashCode(from);
        int toHash   = System.identityHashCode(to);

        if (fromHash < toHash) {
            synchronized (from) {
                synchronized (to) { doTransfer(from, to, amount); }
            }
        } else if (fromHash > toHash) {
            synchronized (to) {
                synchronized (from) { doTransfer(from, to, amount); }
            }
        } else {
            // 发生极罕见的 hash 碰撞：先抢全局 TIE_LOCK，再依次拿两把锁，彻底消除环路！
            synchronized (TIE_LOCK) {
                synchronized (from) {
                    synchronized (to) { doTransfer(from, to, amount); }
                }
            }
        }
    }

    private static void doTransfer(Account from, Account to, long amount) {
        if (from.balance < amount) throw new IllegalStateException("余额不足");
        from.balance -= amount;
        to.balance += amount;
    }

    static class Account { long balance; }
}
```

此外也可以破坏“持有并等待”或“不可剥夺”：使用 `ReentrantLock.tryLock(timeout, unit)` 限时申请第二把锁，拿不到就立刻释放第一把锁并随机退避重试。

### 15.3 实战排查：看懂真实的 `jstack -l` 死锁转储

线上服务卡死、CPU 却几乎为 0%，第一时间执行 `jps -l` 找到 PID，再执行 `jstack -l <pid>`（或 `jcmd <pid> Thread.print -l`）导出线程栈。下面是一份典型的死锁转储片段，学会看懂这四行关键标记：

```text
"settle-thread" #21 prio=5 os_prio=0 tid=0x00007f... nid=0x4a12 waiting for monitor entry
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.demo.OrderService.settle(OrderService.java:42)
        - waiting to lock <0x000000076b4c2108> (a com.demo.OrderLock)
        - locked <0x000000076b4c20f8> (a com.demo.AccountLock)

"cancel-thread" #22 prio=5 os_prio=0 tid=0x00007f... nid=0x4a13 waiting for monitor entry
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.demo.OrderService.cancel(OrderService.java:68)
        - waiting to lock <0x000000076b4c20f8> (a com.demo.AccountLock)
        - locked <0x000000076b4c2108> (a com.demo.OrderLock)

Found one Java-level deadlock:
=============================
"settle-thread":
  waiting to lock monitor 0x00007f... (object 0x000000076b4c2108, a com.demo.OrderLock),
  which is held by "cancel-thread"
"cancel-thread":
  waiting to lock monitor 0x00007f... (object 0x000000076b4c20f8, a com.demo.AccountLock),
  which is held by "settle-thread"

Found 1 deadlock.
```

排查步骤：
1. 直接拉到 `jstack` 输出最底部，看有没有 `Found one Java-level deadlock`（同时支持 `synchronized` 监视器和 `ReentrantLock` 等 AQS 可拥有同步器）；
2. 配对锁对象地址：`"settle-thread"` 拿着 `0x...20f8` 等 `0x...2108`，`"cancel-thread"` 拿着 `0x...2108` 等 `0x...20f8`，并直接定位到精确代码行号（`OrderService.java:42` 和 `:68`）；
3. 如果用了 `Arthas`，线上直接执行 `thread -b` 即可一键揪出当前阻塞其他线程最多的罪魁祸首线程。

<!--lab:jc-cycle-->

### 15.4 活锁与饥饿（附：线程池饥饿死锁）

1. **活锁（Livelock）**：线程**没有阻塞**（CPU 在忙着转），但一直在互相礼让重试、业务零进展。典型如两个人迎面走同时往左让又同时往右让——代码里常见于两个线程用 `tryLock()` 拿不到第二把锁就释放第一把锁并**按相同固定间隔**重试。**解法**：加入**随机退避时间（Random Backoff）**并设置最大重试次数。
2. **饥饿（Starvation）**：高优先级或抢占能力强的线程源源不断拿走资源，导致某些线程长期轮不到执行（如非公平锁极端竞争、不合理的线程优先级）。
3. **线程池饥饿死锁（`jstack` 查不出来的隐蔽死锁！）**：  
   假设有一个只有 2 个线程的 `FixedThreadPool(2)`。两个父任务 P1、P2 同时占满这 2 个线程，然后各自往**同一个线程池**提交子任务 A、B 并调用 `future.get()` 死等子任务结果！此时 A、B 静静躺在队列里等待空闲线程，而唯一的 2 个线程被 P1、P2 死死占着等 A、B——**整个池彻底卡死**，且因为不是互斥锁环路，`jstack` 底部**完全不会报 `Found deadlock`**！  
   **解法**：父子任务**必须隔离到不同的线程池**，或改用 `CompletableFuture.thenCompose` 异步回调，绝不在线程池任务内部同步阻塞等待同一个池里的子任务。

<!--lab:jc-livelock-->

### 15.5 面试追问

- **问：线上系统突然无响应，`jstack` 没报死锁，可能是什么原因？**
  - **答**：三种高发可能：① **线程池饥饿死锁**（父任务占满线程同步 `get()` 等同池子任务，线程全在 `WAITING` 态）；② **连接池耗尽**（所有工作线程都堵在 `HikariPool.getConnection` 等连接，常见于长事务或锁内慢 RPC）；③ **下游慢 IO 无超时**（大量线程停在 `RUNNABLE` 态的 `socketRead0`）。

---

## 16. 虚拟线程与结构化并发

传统 Java 平台线程（Platform Thread）与操作系统内核线程是 **1:1 映射**的。每条 OS 线程默认占用约 1 MB 栈内存，且内核态上下文切换成本高，单台服务器通常只能开几百到几千个平台线程。在高并发 IO 密集型微服务场景下，大量线程 99% 的时间都在等网络/DB 响应，白白占着宝贵的 OS 线程。

**[JEP 444](https://openjdk.org/jeps/444) 在 JDK 21 正式发布了虚拟线程（Virtual Threads）**，让你继续用最直观的“一请求一线程”同步阻塞风格写代码，同时获得接近异步非阻塞框架（Netty/WebFlux）的百万级并发吞吐。

### 16.1 M:N 调度模型：`Continuation` 与堆上 `StackChunk`

虚拟线程由 **JVM 而非操作系统**调度，采用 **M:N 映射**——将成千上万个虚拟线程动态挂载（Mount）到少量平台线程（称为**载体线程 Carrier Thread**，默认底层是一个 FIFO 模式的 `ForkJoinPool`，线程数等于 CPU 核数）上执行。

```mermaid
sequenceDiagram
    participant V1 as 虚拟线程 1
    participant C as 载体线程 (OS 线程)
    participant H as Java 堆 (StackChunk)
    participant V2 as 虚拟线程 2
    V1->>C: Mount 挂载执行业务代码
    V1->>C: 发起阻塞 IO (如 Socket.read / Thread.sleep)
    C->>H: Continuation.yield()：把栈帧拷贝到堆上 StackChunk
    Note over V1,C: Unmount 卸载！载体线程立刻释放
    V2->>C: 载体线程无缝切换执行虚拟线程 2
    Note over V1: IO 就绪，虚拟线程 1 重新进入调度队列
    H->>C: Continuation.resume()：把 StackChunk 恢复到空闲载体栈
    V1->>C: 继续从刚才暂停的下一行执行
```

**底层核心机制——`Continuation`（协程续体）与 `StackChunk`**：
1. 每个虚拟线程内部都封装了一个 `jdk.internal.vm.Continuation` 对象和一个任务 `Runnable`。
2. 当虚拟线程在载体线程上运行并遇到 JDK 改造过的可卸载阻塞点（如 `Socket` IO、`ReentrantLock.lock()`、`LockSupport.park()`、`Thread.sleep()`、`BlockingQueue.take()`）时，JVM 内部触发 **`Continuation.yield()`**：
   - JVM 把当前虚拟线程在载体线程栈上的调用栈帧**动态裁剪并拷贝到 Java 堆上的 `StackChunk` 对象**里保存起来（初始仅几百字节，按需伸缩，而非 OS 线程固定的 1 MB！）；
   - 载体线程立刻恢复自由，去执行队列里的下一个虚拟线程，**整个过程纯用户态完成，零操作系统内核线程切换**！
3. 当底层 epoll/kqueue 通知 IO 就绪或 `unpark` 触发时，调度器把该虚拟线程重新提交到载体 `ForkJoinPool`，空闲载体线程执行 **`Continuation.resume()`**，把堆上的 `StackChunk` 恢复回栈帧，代码仿佛从未离开过一样继续往下跑（恢复时换了另一条载体线程完全正常，`Thread.currentThread()` 始终返回该虚拟线程本身）。

### 16.2 Pinning（钉住）的底层根因与 JEP 491 演进

在 **JDK 21 ~ JDK 23** 中，虚拟线程有一个面试必考的头号痛点——**Pinning（钉住载体线程）**：虚拟线程在 `synchronized` 代码块/方法内部发生阻塞 IO 时，**无法卸载（Unmount）**，会把底层的载体 OS 线程一起死死钉住！如果载体池只有 8 个线程，同时来 8 个在 `synchronized` 里睡 5 秒的虚拟线程，整个服务的虚拟线程调度器就会瞬间卡死。

**为什么 JDK 21~23 中 `synchronized` 会导致 Pinning？（讲清根因直接秒杀面试官！）**
1. **HotSpot `ObjectMonitor` 所有者绑定**：在 JDK 21~23 的 HotSpot 实现里，重量级锁 `ObjectMonitor._owner` 记录的是**底层载体 OS 线程**的身份，而不是虚拟线程对象。如果允许虚拟线程持锁期间卸载，换另一个虚拟线程挂载到同一载体线程上，载体线程就会误以为“自己已经持有这把锁”从而错误重入！
2. **C++ 本地监视器栈帧无法搬到 Java 堆**：进入 `synchronized` 会在载体线程的本地调用栈上留下与 C++ 运行时/Monitor 强绑定的状态帧，`Continuation.yield()` 只能安全拷贝纯 Java 栈帧到堆上的 `StackChunk`，遇到这类栈帧或 **JNI / `native` 方法调用** 时必须禁止卸载。

**演进与应对**：
- **JDK 21 ~ 23 的解决方案**：在包含长时间阻塞 IO 的临界区里，用 **`ReentrantLock` 替代 `synchronized`**（`ReentrantLock` 是纯 Java 实现的 AQS，所有者记录的是 `Thread.currentThread()` 即虚拟线程本身，挂起走 `LockSupport.park()`，可完美卸载！）。排查可用 `-Djdk.tracePinnedThreads=full` 或 JFR 事件 `jdk.VirtualThreadPinned`。
- **JDK 24+ 的彻底修复（[JEP 491](https://openjdk.org/jeps/491): Synchronize Virtual Threads without Pinning）**：HotSpot 重构了监视器实现，将对象锁的所有权从载体 OS 线程解耦、直接归属到 **`VirtualThread` 实例本身**，使虚拟线程在 `synchronized` 内部阻塞或等待进入监视器时也能正常卸载并释放载体线程！（注：调用 `native` / JNI 方法期间阻塞仍会 Pinning，但日常 Java 生态里的 `synchronized` 历史包袱在 JDK 24+ 已彻底解除。）

<!--lab:jc-carriers-->

### 16.3 结构化并发：`StructuredTaskScope`

传统线程池里，主线程拆出 2 个子任务（比如同时查用户档案和查订单），如果其中一个子任务立刻抛异常，另一个子任务往往还在后台白跑（线程泄漏），而且父线程被取消时很难自动级联取消所有子任务。

**结构化并发（`StructuredTaskScope`）**把并发子任务的生命周期严格绑定到当前词法作用域（`try-with-resources` 块）里：入口分叉、出口必汇合，绝不遗留“孤儿线程”。

下面是 **JDK 21~24 预览 API** 中最经典的 `ShutdownOnFailure`（Fail-Fast：任一子任务失败立刻取消其余兄弟任务）可运行示例（编译运行需加 `--enable-preview`）：

```java
import java.util.concurrent.*;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class StructuredOrderDemo {
    record OrderView(String user, int stock) {}

    static OrderView loadOrderView() throws Exception {
        // ShutdownOnFailure：任一子任务抛出异常，作用域立刻取消其他尚未完成的子任务
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            Subtask<String> userTask  = scope.fork(() -> fetchUser());
            Subtask<Integer> stockTask = scope.fork(() -> fetchStock());

            scope.join()            // 等待全部完成，或因某个失败提前唤醒
                 .throwIfFailed();  // 若有子任务失败，立刻把异常抛给调用方

            // 走到这里时，两个子任务保证全部成功完成，get() 无阻塞直接取值
            return new OrderView(userTask.get(), stockTask.get());
        } // 离开 try 块自动 close()：确保所有子虚拟线程均已彻底终止，杜绝线程泄漏
    }

    static String fetchUser() throws InterruptedException {
        Thread.sleep(50);
        return "Alice";
    }

    static int fetchStock() throws InterruptedException {
        Thread.sleep(80);
        return 100;
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadOrderView());
    }
}
```

> **版本注记**：JDK 25 的第五次预览（[JEP 505](https://openjdk.org/jeps/505)）将工厂方式演进为 `try (var scope = StructuredTaskScope.open())`（默认即全部成功或快速失败策略，也支持传入自定义 `Joiner`）。核心语义“词法作用域绑定生命周期 + Fail-Fast 取消”一脉相承。

### 16.4 虚拟线程使用规范与四大避坑

1. **绝不要池化虚拟线程！** 虚拟线程创建和销毁成本极低，用完即弃（`Executors.newVirtualThreadPerTaskExecutor()`），把虚拟线程放进固定池里毫无意义。
2. **用 `Semaphore` 保护稀缺下游**：过去 32 个平台线程顺带充当了“数据库并发上限 32”的隐形阀门；换成虚拟线程后，10 万个并发请求会瞬间一起冲向数据库连接池。务必用 `Semaphore` 或限流组件保护数据库/三方接口。
3. **CPU 密集型任务不要盲目换虚拟线程**：没有阻塞卸载点时，10 万个纯计算虚拟线程挤在 8 个载体线程上不仅不会更快，反而增加调度开销；CPU 密集型依然用固定平台线程池（核数 + 1）。
4. **警惕 `ThreadLocal` 缓存大对象**：100 万个虚拟线程如果每个都在 `ThreadLocal` 里缓存一个 64 KB 缓冲区，瞬间吃掉 64 GB 堆内存！只读上下文传递优先改用 **`ScopedValue`**。

### 16.5 面试追问

- **问：虚拟线程底层是怎么做到阻塞 IO 不占 OS 线程的？**
  - **答**：靠 JVM 的 **`Continuation`（续体）+ 堆上 `StackChunk`** 实现 M:N 调度。虚拟线程挂载在 `ForkJoinPool` 载体线程上执行，遇到 JDK 支持的阻塞操作时触发 `Continuation.yield()`，把当前栈帧拷贝到 Java 堆上的 `StackChunk` 中并卸载释放载体线程；IO 就绪后由调度器重新挂载到空闲载体线程，执行 `Continuation.resume()` 恢复栈帧继续运行。
- **问：JDK 21 虚拟线程的 Pinning 问题根因是什么？JDK 24 是怎么解决的？**
  - **答**：JDK 21~23 中 HotSpot 的 `ObjectMonitor` 锁所有权绑定在底层载体 OS 线程上，且 `synchronized` 涉及本地监视器栈帧，无法安全卸载到堆上，因此持 `synchronized` 锁阻塞会把载体线程钉住（需临时改用 `ReentrantLock`）。JDK 24 的 **JEP 491** 重构了对象监视器，使锁所有权直接归属 `VirtualThread` 对象而非载体线程，从而消除了 `synchronized` 导致的 Pinning。

---

## 17. 高并发实战与排查

这一章把全书知识收束到线上工程落地：容量估算、过载观测、高频反模式、排查命令，以及一道串联跨书视角的真实超时故障复盘。

### 17.1 线程数估算与瓶颈识别

经验公式只是压测的**初始基准值**，绝不能直接拍脑袋当终态：

| 任务类型 | 初始估算公式 | 核心说明 |
|---|---|---|
| CPU 密集型 | $N_{\text{CPU}} + 1$ | 线程极少阻塞，多开只会增加上下文切换开销 |
| IO 密集型 | $N_{\text{CPU}} \times U \times \left(1 + \dfrac{T_{\text{wait}}}{T_{\text{compute}}}\right)$ | 例如 8 核、目标利用率 $U=0.75$、单任务 5ms 计算 + 15ms 等 IO，初始约 $8 \times 0.75 \times 4 = 24$ |
| 虚拟线程 | 每任务一个 + `Semaphore` 限下游 | IO 密集型直接切换模型，不再手算线程池大小 |

同时牢记排队论里的 **利特尔法则（Little's Law）**：稳定系统中，平均在途并发量 $L = \lambda \times D$（吞吐率 $\lambda$ × 平均响应时间 $D$）。比如系统每秒处理 600 请求、平均耗时 40ms（0.04s），平均在途请求数约为 $600 \times 0.04 = 24$。

**最关键的工程认知：加线程数无法突破下游硬上限！**  
如果数据库连接池只有 12 条连接、每次 SQL 占 15ms，理论吞吐上限就是 $12 / 0.015 = 800\text{ QPS}$。盲目把业务线程池从 24 扩到 200，多出来的 176 个线程只会全堵在等连接上，吞吐纹丝不动，尾延迟反而因为排队拉长而暴涨。

<!--lab:jc-capacity-->

### 17.2 队列积压与过载观测

线上过载时，只盯“有没有触发拒绝策略”往往太晚——等队列彻底打满才告警，前面几百个请求早已在队列里排到超时。判断系统是否进入过载，要看**到达速率（$\lambda$）与处理速率（$\mu$）的差值**，即队列长度的增长斜率：
- 只要 $\lambda > \mu$，队列就会线性增长；比如 $\lambda=160/\text{s}$、$\mu=100/\text{s}$，过载 10 秒就会积压 600 个任务，即使流量立刻回落到 $80/\text{s}$，净消化速度也只有 $20/\text{s}$，还需要整整 30 秒才能排空！
- 监控线程池必须同时采集四个指标：**活跃线程数、队列当前长度、已完成任务数、拒绝次数**，并对队列使用率（如超过 70%）提前告警。

<!--lab:jc-backlog-->

### 17.3 高频编码反模式自查清单

| 反模式 | 线上后果 | 正确做法 |
|---|---|---|
| `volatile int count; count++` | 丢更新（复合操作非原子） | `AtomicInteger` / `LongAdder` |
| 锁内做 RPC / 查库 | 持锁时间暴涨，全局吞吐崩塌 | 锁内只做内存读写或拷贝快照，IO 移出临界区 |
| `Lock` 忘记在 `finally` 中 `unlock` | 异常路径永久死锁 | `lock()` 放 `try` 外，严格 `try { ... } finally { unlock(); }` |
| 线上用 `Executors.newFixedThreadPool` / `CachedThreadPool` | 无界队列 OOM 或线程数爆炸 | 手动 `new ThreadPoolExecutor`，有界队列 + 命名工厂 |
| `submit()` 后不调 `future.get()` | 异常被 `FutureTask` 吞掉，静默失败 | 任务内 `try-catch` 打日志，或统一获取/监控 Future |
| 线程池中用 `ThreadLocal` 不清理 | 内存泄漏 + 跨请求用户数据串用 | `static final` + `finally` 调 `remove()`；跨线程用 TTL / `ScopedValue` |
| `wait()` 条件用 `if` 判断 | 虚假唤醒或条件已被抢先消费 | 一律用 `while (!condition)` |
| `CompletableFuture` 混用 `commonPool` 跑阻塞 IO | 拖垮同进程所有并行流与异步任务 | 显式传入隔离的自定义业务线程池 |

### 17.4 线上排查工具速查

| 工具 / 命令 | 核心用途 | 典型信号解读 |
|---|---|---|
| `jps -l` / `jcmd -l` | 定位 Java 进程 PID | 核对容器内外 PID 与主类名 |
| `jstack -l <pid>` / `jcmd <pid> Thread.print -l` | 导出全量线程栈与锁信息 | 大量 `BLOCKED` 指向同一锁 → 锁竞争；末尾 `Found one Java-level deadlock` → 死锁 |
| `jcmd <pid> Thread.dump_to_file -format=json out.json` | 导出虚拟线程全量转储（JDK 21+） | 传统 `jstack` 不展示虚拟线程，排查虚拟线程必须用此命令 |
| `top -Hp <pid>` + `printf "%x\n" <tid>` | 定位 CPU 飙高的具体线程 | 把十六进制线程 ID 对照 `jstack` 的 `nid`，定位死循环或高频 CAS 自旋 |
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

---

## 18. 高频自测题与参考资料

### 18.1 分主题 53 题自测表

先遮住右侧“一句话要点”自己口述一遍，再核对；能顺畅答出 80% 以上，校招并发基础就稳了。

| 主题 | 高频问题 | 一句话要点 |
|---|---|---|
| 线程 | 创建线程的几种方式 | `Thread`/`Runnable`/`Callable`，本质都经由 `Runnable` 执行 |
| 线程 | 六种线程状态 | `NEW` / `RUNNABLE` / `BLOCKED` / `WAITING` / `TIMED_WAITING` / `TERMINATED` |
| 线程 | `sleep` 和 `wait` 区别 | `sleep` 不释放锁（`Thread` 静态）；`wait` 释放锁（`Object` 实例，需在锁内） |
| 线程 | 如何安全停止线程 | 协作式 `interrupt()` + 检查中断标志 + 捕获 `InterruptedException` 后恢复标志 |
| JMM | 并发三要素与根源 | 原子性（线程切换）、可见性（CPU 缓存/JIT 提升）、有序性（指令重排/Store Buffer） |
| JMM | `happens-before` 规则 | 程序序、监视器锁、`volatile`、`start`、`join`、中断、`final`、传递性 |
| JMM | `r1==0 && r2==0` 硬件根因 | 多核异步 Store Buffer 导致 Store-Load 重排，需 `StoreLoad` 屏障刷空写缓冲 |
| `volatile` | `volatile` 保证什么 | 可见性 + 有序性，**不保证**复合操作原子性 |
| `volatile` | `volatile` 底层实现 | JMM 四种内存屏障，x86 写用 `lock` 前缀指令刷 Store Buffer 并触发 MESI 失效 |
| `volatile` | DCL 单例为何要 `volatile` | 禁止 `new` 的初始化与赋引用重排序，防暴露半成品对象 |
| `synchronized` | 64 位 Mark Word 与 `hashCode` | 偏向锁占用了 `31 bit hashCode` 位置，算过 `identityHashCode` 无法偏向/触发膨胀 |
| `synchronized` | 轻量级锁加解锁过程 | 栈帧建 `Lock Record` 拷贝 `Displaced Mark Word`，CAS 改对象头指向它（重入填 `null`） |
| `synchronized` | `ObjectMonitor` 队列 | `_cxq`（新竞争栈）→ `_EntryList`（候选）→ `_owner`（持锁）；`wait` 进 `_WaitSet` |
| `synchronized` | `wait` 为何要在锁内且用 `while` | 防丢失唤醒；`while` 防虚假唤醒与条件被抢先改回 |
| CAS | CAS 原理 | CPU 原子指令（x86 为 `lock cmpxchg`）比较并交换，失败自旋重试 |
| CAS | CAS 三大缺点 | 高竞争自旋烧 CPU、只能保单变量原子、ABA 问题（无锁栈节点复用会丢数据） |
| CAS | ABA 怎么解决 | `AtomicStampedReference` 加版本号，或 `AtomicMarkableReference` |
| CAS | `LongAdder` 原理与取舍 | `base` + `Cell[]` 分段累加 + `@Contended` 防伪共享；写高吞吐，但 `sum()` 弱一致 |
| AQS | AQS 核心结构 | `volatile int state` + CLH 变体双向等待队列 + 模板方法 |
| AQS | 为什么 `unparkSuccessor` 从 `tail` 倒扫 | `enq` 尾插先连 `prev`、CAS `tail`、最后才回填 `pred.next`，`next` 可能短暂为 `null` |
| AQS | `waitStatus` 五种值 | `0` 初始、`1` CANCELLED、`-1` SIGNAL（通知后继）、`-2` CONDITION、`-3` PROPAGATE |
| AQS | `ConditionObject` 原理 | 锁上的单向条件队列，`signal` 将节点 CAS 改状态并 `enq` 转移到 AQS 同步队列争锁 |
| Lock | `ReentrantLock` vs `synchronized` | 手动 `finally` 释放、可中断、超时 `tryLock`、可选公平（`hasQueuedPredecessors`）、多 `Condition` |
| Lock | 公平锁为什么吞吐低 | 严格 FIFO 禁插队，每次释放必触发唤醒与内核上下文切换 |
| Lock | 锁降级与锁升级 | 写锁→拿读锁→放写锁（支持，防写者插入）；读锁升级写锁会死锁（不支持） |
| Lock | `StampedLock` 乐观读 | 不加锁拿 `stamp`，先拷贝到局部变量再 `validate`，失败退化悲观读；不可重入 |
| 并发集合 | `ConcurrentHashMap` JDK 8 | 空桶 CAS 无锁插入，非空桶 `synchronized` 锁头节点，读无锁，协助扩容 |
| 并发集合 | 扩容高低位拆分证明 | 新容量 $2n$ 比旧容量 $n$ 多看高位 `fh & n`：为 0 留原位 `i`，非 0 迁至 `i + n` |
| 并发集合 | 为何禁止 `null` 键值 | 并发下 `get(k) == null` 无法可靠区分“键不存在”与“值为 `null`” |
| 并发集合 | `CopyOnWriteArrayList` | 写时复制整份数组、读无锁快照；适合读极多写极少小列表 |
| 并发集合 | `LinkedBlockingQueue` 双锁 | `putLock` + `takeLock` + `AtomicInteger count` 实现读写并行；默认无界必须传容量 |
| 并发集合 | `SynchronousQueue` & `DelayQueue` | 前者零容量手递手交接；后者 `PriorityQueue` + Leader-Follower 防惊群 |
| 线程池 | `ctl` 位运算与 5 种状态 | 高 3 位状态（RUNNING/SHUTDOWN/STOP/TIDYING/TERMINATED），低 29 位线程数 |
| 线程池 | 任务执行流程与二次检查 | 核心→队列（入队后二次查关机与 0 线程补建）→救急（直跑 firstTask）→拒绝 |
| 线程池 | `Worker` 为何继承 AQS 做不可重入锁 | 区分空闲与忙碌线程（`interruptIdleWorkers` 用 `tryLock`），不可重入防任务内自中断 |
| 线程池 | `execute` vs `submit` 异常差异 | `execute` 直接抛出打栈并重建线程；`submit` 被 `FutureTask` 捕获吞掉，不 `get()` 不可见 |
| 线程池 | 四种拒绝策略与禁用 `Executors` | `Abort`/`CallerRuns`/`Discard`/`DiscardOldest`；`Executors` 易致无界队列 OOM 或线程爆炸 |
| 线程池 | 优雅关闭步骤 | `shutdown()` → `awaitTermination()` → 超时后 `shutdownNow()` |
| `ThreadLocal` | `ThreadLocalMap` 开放寻址 | 存在 `Thread` 自己身上，线性探测 + `0x61c88647` 散列，`expungeStaleEntry` 重排防断链 |
| `ThreadLocal` | 为何会内存泄漏与串数据 | 弱 key 强 value 致核心线程长期滞留；不 `remove()` 还会让下个请求读到旧用户数据 |
| `ThreadLocal` | 线程池上下文传递与 `ScopedValue` | `InheritableThreadLocal` 在线程池失效，需手动包装/TTL；JDK 25 虚拟线程首选 `ScopedValue` |
| 工具类 | `CountDownLatch` vs `CyclicBarrier` | 一次性倒计数等事件（AQS 共享） vs 可循环多轮互相等齐（`ReentrantLock`） |
| 工具类 | `Semaphore` 限流本质 | 限制**同时在途并发数**，不是 QPS 速率；`release()` 不查所有者 |
| 异步 | `CompletableFuture` 默认池 | `ForkJoinPool.commonPool()`，生产跑阻塞 IO 必须传自定义隔离线程池 |
| 异步 | `thenApply` vs `thenCompose` | 同步值转换（`map`） vs 扁平化串联下一个异步任务（`flatMap`） |
| 异步 | 异步异常与 `ForkJoinPool` 窃取 | `exceptionally`/`handle`/`whenComplete`；双端队列本地 LIFO 队尾、窃取 FIFO 队头 |
| 死锁 | 四必要条件与 `tieLock` 破序 | 互斥/持有并等待/不可剥夺/循环等待；统一锁序，hash 碰撞用全局 `tieLock` 兜底 |
| 死锁 | 线上排查与线程池饥饿死锁 | `jstack -l` 查 `deadlock` 或 Arthas `thread -b`；父子任务同池 `get()` 会隐蔽卡死 |
| 虚拟线程 | 虚拟线程底层原理 | JVM M:N 调度，`Continuation.yield/resume` 把栈帧在载体栈与堆上 `StackChunk` 间切换 |
| 虚拟线程 | Pinning 根因与 JEP 491 | JDK 21~23 `ObjectMonitor` 绑载体线程导致 `synchronized` 钉住；JDK 24 JEP 491 彻底修复 |
| 虚拟线程 | 适用场景与 `StructuredTaskScope` | 适合高并发 IO，**不池化**，用 `Semaphore` 限下游；结构化并发绑定词法生命周期与 Fail-Fast |
| 实战 | 线程数估算与利特尔法则 | CPU：`N+1`；IO：`N*U*(1+W/C)`；在途量 `L = λD`，加线程不能突破下游连接池上限 |
| 实战 | 锁内做 IO 与超时的坑 | 锁内 IO 拖垮吞吐；`Future.cancel(true)` 不能回滚已发出的数据库写操作，需幂等反查 |

### 18.2 考前 30 分钟速记

- **JMM**：原子性（切换）、可见性（缓存/JIT 提升）、有序性（Store Buffer/重排）；靠 `happens-before` 8 条规则和 `final` 防逸出推导跨线程可见性。
- **`volatile`**：可见性 + 有序性，不保原子性；底层靠内存屏障（x86 写用 `lock` 前缀），用于状态标志、不可变快照与 DCL 单例。
- **`synchronized`**：64 位 Mark Word（算过 `hashCode` 禁偏向）、轻量级锁栈帧 `Lock Record` + CAS、重量级锁 `ObjectMonitor`（`_cxq`/`_EntryList`/`_owner`/`_WaitSet`）；JDK 15 起默认禁用偏向锁；`wait()` 必须在锁内配合 `while`。
- **CAS 与 AQS**：CAS 硬件 `lock cmpxchg`（自旋/单变量/ABA 栈反例），热点统计用 `LongAdder`；AQS = `volatile state` + CLH 双向队列（`enq` 尾插决定 `unparkSuccessor` 必从 `tail` 倒扫）+ 模板方法 + `ConditionObject`。
- **并发集合**：`ConcurrentHashMap` JDK 8 空桶 CAS + 非空桶 `synchronized` 头节点 + 高位 `fh & n` 协助扩容 + 无锁读；`LinkedBlockingQueue` 双锁分离 + `AtomicInteger`；`CopyOnWriteArrayList` 写时复制。
- **线程池**：`ctl` 高 3 位状态低 29 位计数；先核心 → 队列（二次检查）→ 救急 → 拒绝；`Worker` 继承 AQS 做不可重入锁区分空忙；`submit()` 吞异常；手动构造、有界队列、优雅停机。
- **`ThreadLocal` 与虚拟线程**：`ThreadLocalMap` 开放寻址线性探测，弱 key 强 value 必在 `finally` 调 `remove()`；虚拟线程靠 `Continuation` + `StackChunk` 卸载载体，JDK 24 JEP 491 修复 `synchronized` Pinning，不池化、配 `Semaphore`、`ScopedValue` 传上下文。

### 18.3 参考资料

- [JLS §17.4–17.5：Java Memory Model、happens-before 与 final 语义](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4)
- [JEP 374：Disable and Deprecate Biased Locking](https://openjdk.org/jeps/374)
- [JEP 444：Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491：Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [JEP 505 / 506：Structured Concurrency & Scoped Values](https://openjdk.org/jeps/506)
- 《Java 并发编程实战》（Brian Goetz 等）
- 《Java 并发编程的艺术》（方腾飞等）
- 《Effective Java》第 3 版第 11 章（并发）
- 阿里巴巴《Java 开发手册》并发处理规约
